#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    // `dfs-core/src/pcap.rs` is the only native module that shipped without a
    // single test, and it is almost entirely offset arithmetic over a file that
    // arrived from an untrusted device. This target is the missing coverage: the
    // wrapper writes the input to a temporary file and calls the production
    // `analyze_pcap_native`, which exercises the classic-pcap reader, the pcapng
    // block reader, per-packet link-layer dispatch and the DNS name decoder.
    let _ = dfs_core::fuzz_api::pcap_analyze_json(data);
});
