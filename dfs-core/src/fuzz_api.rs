//! Panic-free entry points for the `cargo-fuzz` targets.
//!
//! Why this module exists: the four targets in `dfs-core/fuzz/fuzz_targets/`
//! could not be built. Each called a `#[pyfunction]` directly, but every one of
//! them takes `Python<'_>` as its first argument (`binary::parse_dex_header_json(py,
//! bytes)`), the modules holding them are private to this crate, and the SQLite
//! target had an empty body because `sqlite_bulk::sqlite_table_to_json` takes a
//! *path* rather than bytes. So the fuzzing capability was not "unused" — it was
//! never compilable, which is why it has never produced a finding.
//!
//! These wrappers are that missing layer, and nothing more: each one calls the
//! same code the product calls, converts a `PyErr` into a string (a parse error
//! is a normal fuzz outcome, not a crash), and never panics. Inputs that need a
//! path are written to a temporary file for the duration of the call, because
//! that is how the product reaches those parsers.
//!
//! Kept out of the `#[pymodule]` registration on purpose: these are not part of
//! the Python API.

use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Once;

/// Longest input handed to a path-based parser. The parsers have their own
/// (much larger) limits; this one keeps the fuzzer from writing megabytes to
/// disk on every iteration.
const MAX_TEMP_FILE_BYTES: usize = 64 * 1024;

/// How many artifact payloads a single correlation input may expand to.
const MAX_CORRELATION_PAYLOADS: usize = 8;

static INIT: Once = Once::new();
static TEMP_FILE_COUNTER: AtomicU64 = AtomicU64::new(0);

fn init_python() {
    INIT.call_once(pyo3::Python::initialize);
}

/// Render a parser result as a string. Errors are strings on purpose: the fuzz
/// targets assert "did not panic", so a rejected input must not look like a
/// crash.
fn rendered(result: pyo3::PyResult<String>) -> String {
    match result {
        Ok(json) => json,
        Err(err) => format!("error: {err}"),
    }
}

/// Parse a DEX header from raw bytes.
pub fn dex_header_json(dex_bytes: &[u8]) -> String {
    init_python();
    rendered(pyo3::Python::attach(|py| {
        crate::binary::parse_dex_header_json(py, dex_bytes)
    }))
}

/// Parse a single IPv4 packet header from raw bytes.
pub fn ipv4_header_json(packet_bytes: &[u8]) -> String {
    init_python();
    rendered(pyo3::Python::attach(|py| {
        crate::network::parse_ipv4_header_json(py, packet_bytes)
    }))
}

/// Correlate artifacts from newline-delimited JSON payloads.
///
/// The product passes a list of artifact payloads; a fuzz input is one buffer,
/// so newlines separate the payloads. The payload count is capped so one input
/// cannot make the correlation pass dominate the run.
pub fn correlate_artifacts_json(text: &str) -> String {
    init_python();
    let payloads: Vec<String> = text
        .split('\n')
        .take(MAX_CORRELATION_PAYLOADS)
        .map(str::to_string)
        .collect();
    rendered(pyo3::Python::attach(|py| {
        crate::correlation::correlate_artifacts_json(py, payloads)
    }))
}

/// Read a SQLite database image and extract rows, the way the product does.
pub fn sqlite_table_json(db_bytes: &[u8]) -> String {
    if db_bytes.len() > MAX_TEMP_FILE_BYTES {
        return format!("skipped: input exceeds {MAX_TEMP_FILE_BYTES} bytes");
    }
    init_python();
    with_temp_file(db_bytes, "sqlite", |path| {
        let path = path.to_string_lossy().into_owned();
        rendered(pyo3::Python::attach(|py| {
            crate::sqlite_bulk::sqlite_table_to_json(py, &path, "sqlite_master", 8)
        }))
    })
}

/// Analyze a capture container (pcap or pcapng) from raw bytes.
pub fn pcap_analyze_json(capture_bytes: &[u8]) -> String {
    if capture_bytes.len() > MAX_TEMP_FILE_BYTES {
        return format!("skipped: input exceeds {MAX_TEMP_FILE_BYTES} bytes");
    }
    init_python();
    with_temp_file(capture_bytes, "pcap", |path| {
        let path = path.to_string_lossy().into_owned();
        rendered(pyo3::Python::attach(|py| {
            crate::pcap::analyze_pcap_native(py, &path)
        }))
    })
}

/// A temporary file that removes itself, so a fuzz run cannot fill the disk.
struct TempFile {
    path: std::path::PathBuf,
}

impl Drop for TempFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

fn with_temp_file<F>(bytes: &[u8], label: &str, call: F) -> String
where
    F: FnOnce(&Path) -> String,
{
    let counter = TEMP_FILE_COUNTER.fetch_add(1, Ordering::Relaxed);
    let unique = format!(
        "dfs_fuzz_{}_{}_{}.{label}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|elapsed| elapsed.as_nanos())
            .unwrap_or(0),
        counter,
    );
    let temp = TempFile {
        path: std::env::temp_dir().join(unique),
    };
    if std::fs::write(&temp.path, bytes).is_err() {
        return "skipped: could not write temporary input".to_string();
    }
    call(&temp.path)
}
