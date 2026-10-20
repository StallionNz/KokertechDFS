//! Corpus replay for the `cargo-fuzz` targets (see `dfs-core/fuzz/README.md`).
//!
//! `cargo fuzz` needs a nightly toolchain and a libFuzzer runtime, so it is not
//! part of `cargo test --workspace`. This file is the part that can run
//! everywhere: it pushes every committed seed through the same entry point its
//! target uses, then through a deterministic mutation sweep. It catches the two
//! failure modes a fuzz corpus actually has in practice — a target that no
//! longer compiles, and a corpus that has rotted into inputs the parser rejects
//! on the first byte — neither of which a scheduled fuzzer would ever report,
//! because a rejected input is a normal outcome.

use std::fs;
use std::path::{Path, PathBuf};

/// One entry per `[[bin]]` in `dfs-core/fuzz/Cargo.toml`.
const TARGETS: [&str; 5] = [
    "correlate",
    "ipv4_header",
    "parse_dex_header",
    "pcap_analyze",
    "sqlite_table",
];

/// Seeds whose parser must reach the real parse path, and the JSON that proves
/// it did. A corpus that only exercises the "reject this" early return would
/// still pass a no-panic check while fuzzing nothing.
const SEEDS_THAT_MUST_PARSE: [(&str, &str, &str); 5] = [
    (
        "parse_dex_header",
        "dex_header_035_populated.bin",
        "\"magic\"",
    ),
    ("sqlite_table", "sqlite_contacts_page512.bin", "contacts"),
    ("correlate", "correlate_shared_number.bin", "\"edges\""),
    ("ipv4_header", "tcp_syn_443.bin", "\"src\""),
    (
        "pcap_analyze",
        "pcap_classic_micro_le.bin",
        "\"total_packets\"",
    ),
];

/// Mutants per seed. The path-based targets write a temporary file per
/// iteration, so they get a smaller sweep than the in-memory ones.
const MUTANTS_PER_IN_MEMORY_SEED: usize = 128;
const MUTANTS_PER_FILE_SEED: usize = 8;

fn corpus_dir(target: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("fuzz")
        .join("corpus")
        .join(target)
}

fn seeds(target: &str) -> Vec<(String, Vec<u8>)> {
    let dir = corpus_dir(target);
    let entries = fs::read_dir(&dir)
        .unwrap_or_else(|err| panic!("corpus directory {} is unreadable: {err}", dir.display()));
    let mut paths: Vec<PathBuf> = entries
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .filter(|path| path.is_file())
        .collect();
    paths.sort();
    paths
        .into_iter()
        .map(|path| {
            let name = path
                .file_name()
                .expect("corpus entry has a file name")
                .to_string_lossy()
                .into_owned();
            let data = fs::read(&path).expect("corpus seed is readable");
            (name, data)
        })
        .collect()
}

fn replay(target: &str, data: &[u8]) -> String {
    match target {
        "parse_dex_header" => dfs_core::fuzz_api::dex_header_json(data),
        "sqlite_table" => dfs_core::fuzz_api::sqlite_table_json(data),
        "correlate" => dfs_core::fuzz_api::correlate_artifacts_json(&String::from_utf8_lossy(data)),
        "ipv4_header" => dfs_core::fuzz_api::ipv4_header_json(data),
        "pcap_analyze" => dfs_core::fuzz_api::pcap_analyze_json(data),
        other => panic!("no entry point wired for target {other}"),
    }
}

/// xorshift64: deterministic across platforms, so a failure is reproducible.
struct Rng(u64);

impl Rng {
    fn next_byte(&mut self) -> u8 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        (x >> 24) as u8
    }

    fn next_index(&mut self, len: usize) -> usize {
        if len == 0 {
            return 0;
        }
        usize::from(self.next_byte()) % len
    }
}

/// Write `value` into a byte that does not already hold it.
///
/// The naive version (`out[index] = value`) is a no-op on a seed that already
/// has that byte at that offset, and the sweep below asserts every mutant
/// differs from its seed — a mutator that quietly returns the input would make
/// the whole test vacuous.
fn set_or_flip(out: &mut [u8], value: u8, rng: &mut Rng) {
    let index = rng.next_index(out.len());
    if out[index] == value {
        match out.iter().position(|byte| *byte != value) {
            Some(other) => out[other] = value,
            None => out[index] = !value,
        }
        return;
    }
    out[index] = value;
}

fn mutate(seed: &[u8], rng: &mut Rng) -> Vec<u8> {
    let mut out = seed.to_vec();
    if out.is_empty() {
        out.push(rng.next_byte());
        return out;
    }
    match rng.next_index(6) {
        0 => {
            let index = rng.next_index(out.len());
            out[index] ^= 1 << (rng.next_byte() % 8);
        }
        1 => set_or_flip(&mut out, 0x00, rng),
        2 => set_or_flip(&mut out, 0xFF, rng),
        3 => out.truncate(rng.next_index(out.len())),
        4 => {
            let index = rng.next_index(out.len());
            let byte = out[index];
            out.insert(index, byte);
        }
        _ => {
            // XOR with a non-zero byte, so this arm always changes the input.
            let index = rng.next_index(out.len());
            out[index] ^= 1 + (rng.next_byte() % 255);
        }
    }
    out
}

#[test]
fn every_target_has_a_committed_corpus() {
    let empty: Vec<&str> = TARGETS
        .iter()
        .copied()
        .filter(|target| seeds(target).is_empty())
        .collect();
    assert!(
        empty.is_empty(),
        "these targets have no seeds: {empty:?}. Regenerate with `python scripts/gen_fuzz_corpus.py`."
    );
}

#[test]
fn every_seed_is_replayed_through_its_entry_point() {
    for target in TARGETS {
        for (name, data) in seeds(target) {
            let out = replay(target, &data);
            assert!(
                !out.is_empty(),
                "{target}/{name} returned nothing; the entry point did not run"
            );
        }
    }
}

#[test]
fn well_formed_seeds_reach_the_parser() {
    for (target, seed, expected) in SEEDS_THAT_MUST_PARSE {
        let data = seeds(target)
            .into_iter()
            .find(|(name, _)| name == seed)
            .map(|(_, data)| data)
            .unwrap_or_else(|| panic!("{target}/{seed} is missing"));
        let out = replay(target, &data);
        assert!(
            out.contains(expected),
            "{target}/{seed} no longer parses: expected {expected:?} in {out}"
        );
    }
}

#[test]
fn mutated_seeds_do_not_panic() {
    let mut rng = Rng(0x5DEE_CE66_D1CE_1234);
    for target in TARGETS {
        let budget = if target == "sqlite_table" || target == "pcap_analyze" {
            MUTANTS_PER_FILE_SEED
        } else {
            MUTANTS_PER_IN_MEMORY_SEED
        };
        for (name, data) in seeds(target) {
            for round in 0..budget {
                let mutant = mutate(&data, &mut rng);
                assert_ne!(
                    mutant, data,
                    "mutation {round} of {target}/{name} did not change the input"
                );
                let _ = replay(target, &mutant);
            }
        }
    }
}
