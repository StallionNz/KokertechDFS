# Implementation Plan: The recovery totals must count the sidecars

**Track:** recovery_totals_must_count_the_sidecars_20261030
**Source finding:** the fifth observation in
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` §4 ("the recovery summary's
size fields describe the main database file only"), raised by the CFTT SFT-03
WAL action.

## Phase 1: Tests first

- [x] `tests/unit/test_forensics_recovery.py`:
      `test_the_summary_counts_the_sidecars_the_scan_read` builds a database with
      a `-journal` and a `-wal`, and requires `size_bytes` and `scanned_bytes` to
      be the sum of the three files — and that a fragment from each sidecar is
      actually recovered, so the total cannot be a number about files nobody read.
      Fails before the change: `100 == 8348`.
- [x] The same file: `test_a_budget_cut_in_a_sidecar_truncates_the_totals`
      requires 16,384 bytes of evidence and 8,192 scanned when each file is cut at
      4,096, with `truncated: true`. Fails before the change: `8192 == 16384`.
- [x] `tests/conformance/test_cftt_sqlite_recovery.py`:
      `test_the_scan_budget_is_reported_as_truncation` now sums its expectation
      from the files it finds, and requires the fixture to ship a sidecar.
      Fails before the change: `86568 == 65536`.

## Phase 2: Implement

- [x] `_sidecar_paths(db_path)` names the two sidecars once, and both
      `_recovery_sources` and the totals use it, so the files counted are the
      files scanned.
- [x] `_evidence_totals(db_path, budget=...)` returns
      `(size_bytes, scanned_bytes, truncated)` over the database and each sidecar
      present, and the summary takes all three from it.

## Phase 3: Surfaces

- [x] `--max-bytes` help says "each evidence file" rather than "the database";
      the truncation warning already prints the totals, which now include the
      sidecars.
- [x] `docs/USER_MANUAL.md` says the totals cover every file the scan opened and
      why a main-file-only figure was wrong.
- [x] The report's §4 observation is rewritten as closed, with the measured
      before/after totals for the generated WAL action (4,096 → 502,648) and for
      NIST's `sft-03-WAL` file (176,128 → 242,080).

## Phase 4: Verify

- [x] `pytest tests/conformance tests/unit/test_forensics_recovery.py
      tests/unit/test_forensics_cli_commands.py -q` — 67 passed, exit 0.
- [x] The command by hand on NIST's `sft-03-WAL_android.sqlite` reports
      `size_bytes == scanned_bytes == 242080` and `truncated: false`.
- [x] `ruff check`, `ruff format --check` and `ty check` on the changed modules —
      clean.

## Risks

- `--max-bytes` is now visibly per file, because the totals add the allowances
  together: a run with three files and a 4 KiB budget reports 12,288 scanned.
  That is what the scan already did; the alternative — one shared budget — would
  change how much of a sidecar is read and is a separate decision.
- The fields keep their names, so a consumer that read `size_bytes` as "the
  database file" now gets a bigger number. Nothing in the tree reads them that
  way: the console prints both, and no report template uses either.
