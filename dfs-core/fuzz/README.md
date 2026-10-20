# Native fuzzing

Five `cargo-fuzz` targets over the native parsers that consume device evidence,
and the seed corpora they start from.

| Target | Entry point | What it covers |
| --- | --- | --- |
| `parse_dex_header` | `binary::parse_dex_header_json` | DEX header parsing (`nom` field reads, magic, checksum fields) |
| `sqlite_table` | `sqlite_bulk::sqlite_table_to_json` | SQLite page images, opened the way the product opens them |
| `correlate` | `correlation::correlate_artifacts_json` | Cross-artifact correlation over JSON payloads |
| `ipv4_header` | `network::parse_ipv4_header_json` | Per-packet IPv4/TCP/UDP/DNS header parsing |
| `pcap_analyze` | `pcap::analyze_pcap_native` | Classic pcap + pcapng readers, link-layer dispatch, DNS names |

## Running

Run these from `dfs-core/`: `cargo fuzz` looks for `./fuzz/Cargo.toml`, so from
the repository root it stops with "could not read the manifest file"
(`<root>/fuzz/Cargo.toml`). `dfs-core/fuzz/` works as well, and then the corpus
paths below lose their `fuzz/` prefix.

```bash
cargo install cargo-fuzz
rustup toolchain install nightly --profile minimal
cargo +nightly fuzz list                       # the five targets above
cargo +nightly fuzz run pcap_analyze -- -max_total_time=300
```

`fuzz/Cargo.toml` carries an empty `[workspace]` table on purpose: this crate is
deliberately not a member of the product workspace, and without that table Cargo
refuses to build it ("current package believes it's in a workspace when it is
not"), which is why `cargo fuzz` could never run before 2026-10-17.

Each target also accepts the corpus directly, which is what CI does — from
`dfs-core/`, the `working-directory` `.github/workflows/fuzz.yml` uses:

```bash
cargo fuzz run parse_dex_header fuzz/corpus/parse_dex_header -- -runs=0
```

`cargo fuzz` needs nightly (libFuzzer links the sanitizer runtime). The scheduled
job in `.github/workflows/fuzz.yml` installs it; fuzzing is deliberately **not** a
per-pull-request gate.

### Platform support

Rust's `-Zsanitizer=address`, which libFuzzer needs, is not supported for the
`x86_64-pc-windows-msvc` target. Measured 2026-10-17 with nightly 1.101.0 and
re-checked 2026-10-20:
`cargo +nightly fuzz list` succeeds, while `cargo +nightly fuzz build` fails
compiling `wasmtime`/`pyo3` under `--cfg asan`. Running a target therefore needs
Linux (WSL counts) or the scheduled job — this is a platform limit, not a missing
toolchain, and the stable corpus replay below is what covers the parsers on a
Windows host.

## The corpus

`corpus/<target>/` holds the committed seeds — 28 files, all under 2 KB.
`scripts/gen_fuzz_corpus.py` regenerates them and records where each one came
from: real DEX header layouts, real SQLite page images written by `sqlite3`,
correlation payloads in the shape the engine's own test uses, and real protocol
frames encoded by scapy. Nothing is a random string of bytes and nothing carries
device evidence.

Seeds are named `*.bin` on purpose. `.gitignore` excludes `*.db`, `*.sqlite`,
`*.dex`, `*.apk`, `*.pcap` and `*.pcapng` repository-wide, so a seed named after
its container would be missing from a fresh clone.

## Why the targets are shaped this way

They call `dfs_core::fuzz_api`, not the `#[pyfunction]`s. Every parser entry
point takes `Python<'_>` as its first argument and lives in a private module, so
a fuzz target outside the crate cannot call it — and the SQLite parser takes a
file *path*, which is why that target shipped with an empty body. `fuzz_api`
closes that gap: same production code, no GIL argument, a temporary file where a
path is required, and a `PyErr` rendered as a string so a rejected input is an
outcome rather than a crash.

## Corpus replay on stable

`cargo test --workspace` includes `dfs-core/tests/fuzz_corpus.rs`, which replays
every committed seed through its target's entry point and then through a
deterministic mutation sweep. That means the corpus cannot rot silently, an
uncompilable target is caught by normal CI, and a regression in any of these
parsers shows up without waiting for a nightly run. It is not a substitute for a
real fuzzer — the scheduled job is.
