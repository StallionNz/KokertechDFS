#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    // `dfs_core::fuzz_api::dex_header_json` is the pyo3-free wrapper around
    // `binary::parse_dex_header_json`. It never panics: a rejected header comes
    // back as an `error: ...` string, so the only failure libFuzzer can report
    // here is a real one in the parser.
    let _ = dfs_core::fuzz_api::dex_header_json(data);
});
