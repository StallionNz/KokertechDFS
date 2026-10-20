#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    // This target used to have an empty body, because
    // `sqlite_bulk::sqlite_table_to_json` takes a database *path* and random
    // bytes are not a usable one. The wrapper writes the input to a temporary
    // file and calls the production entry point on it, which is the same thing
    // a partial acquisition from a live device does: hand the parser a file that
    // may or may not be a well-formed SQLite image.
    let _ = dfs_core::fuzz_api::sqlite_table_json(data);
});
