# Specification: Continuous fuzzing for the native parsers

**Track type:** `feature` · **Rank 3** · **Findings:** F-8 (scan report §6, ranked §8.4 #3)

## Overview

The native extension parses DEX headers, SQLite pages and cross-artifact
correlation input directly from device evidence — the most attacker-influenced
surfaces in the product. Three `cargo-fuzz` targets exist for exactly those:
`dfs-core/fuzz/fuzz_targets/parse_dex_header.rs`, `sqlite_table.rs` and
`correlate.rs`, with a `dfs-core/fuzz/Cargo.toml`.

None of them has ever run. `ls dfs-core/fuzz` shows only `Cargo.toml` and
`fuzz_targets/`: **no corpus, no seed inputs**. And a tree-wide search for
`cargo fuzz` / `fuzz_targets` outside the fuzz directory returns nothing — no CI
job, no script, no README section. A fuzzing capability exists on paper and has
never produced a finding.

Separately, `dfs-core/src/pcap.rs` is the only Rust module with no `#[cfg(test)]`
block (report §4.3 corrects the raw heuristic: of the six Rust files it
shortlisted, five have 24 inline tests between them — only `pcap.rs` is genuinely
untested).

## Goals

1. Give each target a seed corpus drawn from real evidence shapes.
2. Make fuzzing run — on a schedule, not in the blocking path of every PR.
3. Cover `pcap.rs` with a unit test.

## Requirements

- **R1** (F-8): committed seed corpora for the three targets — a handful of real
  DEX headers, SQLite page images, and correlation blobs, taken from the test
  fixtures rather than invented.
- **R2** (F-8): a runner. A `cargo fuzz run <target>` invocation with an explicit
  time budget, wired into CI. The report's §8.4 ordering puts this *after* rank 2,
  because "a fuzz corpus with no runner decays back to today's state".
- **R3** (F-8): a `pcap.rs` unit test, plus a fourth target for
  `parse_ipv4_header_json`.
- **R4**: fuzzing must not block pull requests. It runs on a schedule (nightly) or
  on manual dispatch, with a bounded `-max_total_time`; it is not a per-PR gate.
- **R5**: crashes found are recorded as artefacts, not silently swallowed — the
  workflow uploads the crash-* inputs and the failing input bytes.
- **R6**: `RUSTFLAGS=-Cdebug-assertions` / ASAN are out of scope; this track makes
  the existing targets run, it does not build an instrumentation pipeline.

## Non-Functional Requirements

- Seed corpora must be small (kilobytes, not megabytes) and must not embed real
  device data — they are fixtures.
- A nightly run must complete within a bounded wall-clock budget.

## Dependencies

- **Rank 2** (`add_ci_pipeline_across_python_rust_and_packaging`). A fuzz job needs
  a pipeline to live in. Confirmed runnable here: the Rust toolchain is installed
  (`cargo 1.97.1`) and `cargo test --workspace` passes locally (264 tests), so the
  targets can be exercised on this machine.

## Acceptance Criteria

- [ ] `ls dfs-core/fuzz` → shows a `corpus/` (or per-target seed dirs) as well as `Cargo.toml` and `fuzz_targets/`.
- [ ] `grep -rl "cargo fuzz" . --exclude-dir=.venv --exclude-dir=target` → **non-empty** (previously empty).
- [ ] Each of the three targets runs for a bounded time and exits 0 with the seeds supplied.
- [ ] `cargo test --workspace` covers `pcap.rs`; the new test fails if the parser is broken.
- [ ] The fuzz job is scheduled, not per-PR, and uploads any crash input.
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
