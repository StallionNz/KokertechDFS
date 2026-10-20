#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    // The per-packet parser behind the Python network API.
    let _ = dfs_core::fuzz_api::ipv4_header_json(data);
});
