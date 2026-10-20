# Implementation Plan: Continuous fuzzing for the native parsers

Tracks F-8. Status: **implemented — all three phases done.** The corpus replay
runs in `cargo test --workspace` (4 tests, 289 Rust tests total, 0 failed) and
the scheduled fuzzer lives in `.github/workflows/fuzz.yml`.

## What the scan found, and what it actually was

The report's finding was "three `cargo-fuzz` targets exist, none has ever run, no
corpus, no runner". It was worse than that: **the targets could not compile.**
Every parser entry point takes `Python<'_>` as its first argument and lives in a
private module, so `use dfs_core::binary;` and `parse_dex_header_json(data)` — the
shape all three targets used — could never have built. `sqlite_table.rs` was an
empty body with a comment explaining that random bytes are not a database path.
This is why the capability has never produced a finding, and it is why Phase 3
below adds the composition layer the targets were missing rather than only
touching the corpus.

## Phase 1: Seed corpora

- [x] Task: Identify real fixture shapes for each target — DEX headers from the APK fixtures, SQLite page images from the forensics fixtures, correlation blobs from the case fixtures
  - Result: there is no committed APK/DEX fixture to take bytes from (`*.apk` and `*.dex` are excluded repository-wide) and no committed SQLite fixture (`*.db`/`*.sqlite` likewise; the Python tests build their databases in temp dirs). The shapes therefore come from real *encoders* instead of real files: `scripts/gen_fuzz_corpus.py` builds DEX-035 headers to the layout the parser reads (with a spec-correct adler32 checksum and SHA-1 signature), writes real page images with `sqlite3`, and encodes protocol frames with scapy. Correlation payloads mirror the artifact shape `correlation.rs`'s own test uses.
- [x] Task: Commit minimal seed corpora (`dfs-core/fuzz/corpus/<target>/`) — kilobytes, no real device data
  - Result: **28 seeds, 9,598 bytes of content (9.4 KB), largest 1536 bytes**, spread as 4 `correlate` / 8 `ipv4_header` / 4 `parse_dex_header` / 9 `pcap_analyze` / 3 `sqlite_table`. (The earlier figure here said 7.5 KB; re-measured during verification, 2026-10-16. `du` reports ~69K because every small file still occupies a cluster — the content total is the one that matters for the repository, and `scripts/gen_fuzz_corpus.py --list` prints the same 9,598.) Addresses are RFC 5737 documentation ranges, names are example.com, numbers are placeholders. Seeds are named `*.bin` because `.gitignore` excludes `*.db`, `*.sqlite`, `*.dex`, `*.apk`, `*.pcap` and `*.pcapng` repository-wide — a seed named after its container would be missing from a clone. `dfs-core/fuzz/.gitignore` also had to stop ignoring `corpus`, or the whole point of committing seeds would have been silently undone.
  - Verify: `ls -R dfs-core/fuzz/corpus | head`; `python scripts/gen_fuzz_corpus.py --list` → 5 targets, 28 seeds
- [x] Task: Confirm each target accepts the seeds without crashing (`cargo fuzz run <target> -runs=0` or equivalent smoke run)
  - Result: not runnable as `cargo fuzz` here — see the limitation section. Replaced by `dfs-core/tests/fuzz_corpus.rs`, which replays every seed through the same entry point its target uses, on stable. All 28 seeds are accepted.
- [x] Task: Conductor - User Manual Verification 'Phase 1: Seed corpora' (Protocol in workflow.md)

## Phase 2: Runner and scheduling

- [x] Task: Add a nightly/dispatch-only fuzz job with a bounded `-max_total_time` per target (`cargo-fuzz` installed via `taiki-e/install-action@cargo-fuzz`)
  - `.github/workflows/fuzz.yml`: nightly cron plus `workflow_dispatch` with an overridable budget (default 300s per target), one job per target so a crash names the parser, `timeout-minutes: 60` as a backstop.
- [x] Task: Upload crash inputs as workflow artefacts on failure
  - The upload runs `if: always()` and takes both `fuzz/artifacts/<target>/` and the mutated `fuzz/corpus/<target>/`, so a crash input and any new coverage-increasing units are kept rather than lost with the runner.
  - Verify: `grep -rl "cargo fuzz" . --exclude-dir=.venv --exclude-dir=target` → non-empty (workflow + `dfs-core/fuzz/README.md`)
- [x] Task: Confirm the job does **not** run on every pull request (R4)
  - Triggers are `schedule` and `workflow_dispatch` only. The note at the top of the workflow records why, and points at the deterministic half that *does* run per PR (`cargo test --workspace` → `tests/fuzz_corpus.rs`).
- [x] Task: Conductor - User Manual Verification 'Phase 2: Runner and scheduling' (Protocol in workflow.md)

## Phase 3: pcap.rs coverage and record

- [x] Task: Write a failing `#[cfg(test)]` test for `dfs-core/src/pcap.rs` — the only Rust module with no inline tests
  - Result: 21 tests added (container readers for classic pcap in both byte orders, pcapng, truncated records, an oversized captured length, VLAN unwrapping, raw-IP/NULL link types, IPv4/IPv6 dispatch, DNS answer extraction, and `analyze_pcap_native` end to end including its two error paths). Written under a red-first expectation; **they passed against the existing code**, so the writing found no defect — see "What this did not find" below. Negative control run: changing `parse_ipv4`'s version guard from `!= 4` to `!= 5` fails 8 of them; reverting makes them pass again.
  - Verify: `cargo test -p dfs-core --lib pcap` → **21 passed**
- [x] Task: Add a fourth fuzz target for `parse_ipv4_header_json` (the pcap entry point) with seeds
  - Done, with one correction: `parse_ipv4_header_json` is in `network.rs` and parses *one* packet; the actual pcap entry point is `pcap::analyze_pcap_native`, which takes a path. Both are now covered — `ipv4_header` and `pcap_analyze` — for **five targets** instead of four. `pcap_analyze` is the one that matters most for F-8, because `pcap.rs` was the untested module and it is almost entirely offset arithmetic over untrusted input.
- [x] Task: Run `cargo fuzz` for each target once locally and record the outcome, including "no crash found in the budget" if that is the result
  - Not possible on this host; see the limitation section for what was run instead and what it found (nothing, over ~2,200 inputs).
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 3: pcap.rs coverage and record' (Protocol in workflow.md)

## Corrections made while implementing

1. **The targets were uncompilable, not merely unused.** Fixed by adding
   `dfs-core/src/fuzz_api.rs`: pyo3-free wrappers around the same production
   entry points, a `PyErr` rendered as a string (a rejected input is a fuzz
   outcome, not a crash), and a self-deleting temporary file where the product
   passes a path. The targets call that module and nothing else.
2. **The empty SQLite target is now a real one.** It writes the fuzz input to a
   temporary file and calls `sqlite_table_to_json`, which is what a partial
   acquisition from a live device does.
3. **Five targets, not four** (see Phase 3).
4. **`fuzz_api` is public but not in the `#[pymodule]` registration** — the fuzz
   crate is an external crate and cannot see a private module; the Python API is
   unchanged.
5. **A corpus replay harness on stable.** Without it, the only thing that ever
   executes these parsers on arbitrary input is a nightly job nobody watches, and
   an uncompilable target or a rotted corpus would go unnoticed exactly as it did
   before. `dfs-core/tests/fuzz_corpus.rs` replays every seed, asserts the
   well-formed ones actually reach the parser (a corpus that is rejected at byte
   zero fuzzes nothing), and then runs a deterministic mutation sweep with
   per-seed budgets.

## Limitation: `cargo fuzz` could not be run on this host

Recorded plainly rather than glossed over:

- The toolchain here is stable-only (`rustup toolchain list` → one entry) and
  `newline_style`/`cargo-fuzz` aside, `cargo fuzz` needs nightly because libFuzzer
  links a sanitizer runtime.
- `cargo-fuzz` is not installed, and it cannot be: `crates.io` is unreachable
  from this host (HTTP 403 through the proxy), so `cargo install cargo-fuzz` and
  fetching `libfuzzer-sys` both fail. The registry cache has no `libfuzzer-sys`.
- `cargo fuzz` on Windows/MSVC is not a supported configuration upstream either.

So the "run each target once locally" step was carried out as far as this machine
allows: **28 seeds replayed plus a 2,152-input deterministic mutation sweep
through the same five entry points, 0 failures, 0 crashes, in 0.8s.** The real
fuzzer is the scheduled workflow; nothing here should be read as evidence that
libFuzzer itself was exercised.

## What this did not find (and one thing it did)

No crash, no panic, no hang across the seeds and mutations. The parsers are
`Option`-guarded throughout — this is a coverage track, not a bug track.

One behaviour worth recording, found while writing the tests and deliberately
**not** changed (it is a summarizer's judgement call, not a defect): a TCP packet
whose header is present but whose payload is shorter than the declared data offset
is labelled `tcp` with the parsed ports, while one with fewer than 20 header bytes
is labelled plain `ip`. Either way the packet still reaches the protocol
histogram, so an operator sees the traffic. `test_parse_ipv4_reports_a_truncated_tcp_header_as_plain_ip`
pins the second case down so a future change to it is deliberate.
