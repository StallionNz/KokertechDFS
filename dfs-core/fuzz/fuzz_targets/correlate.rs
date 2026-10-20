#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    // Payloads are newline-delimited; see `fuzz_api::correlate_artifacts_json`.
    if let Ok(text) = std::str::from_utf8(data) {
        let _ = dfs_core::fuzz_api::correlate_artifacts_json(text);
    }
});
