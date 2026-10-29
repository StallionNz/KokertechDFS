# Implementation Plan: Report the SQLite header's journal version

**Track:** report_the_header_journal_version_20261030
**Source finding:** G-1 in `docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`
(CFTT SFT-01, CA-04/CA-05)
**Landed:** `60193ab` was the report; this track's code and tests landed 2026-10-30.

## Phase 1: Tests first

- [x] `tests/unit/test_forensics_sqlite_analyzer.py`: a WAL database whose `-wal`
      is gone reports the header's `write_version`/`read_version` and
      `header_journal_mode: "wal"` beside `journal_mode: "delete"` —
      `test_the_header_journal_version_is_reported_beside_the_connections`.
- [x] The same test file: a PERSIST and an OFF database report
      `header_journal_mode: "rollback"` with versions `1`, and `journal_mode`
      stays the connection's —
      `test_a_rollback_journal_file_reports_the_header_it_has[PERSIST|OFF]`.
- [x] A non-SQLite or missing file reports all three header fields as `null` —
      `test_a_file_without_a_sqlite_header_reports_no_journal_version`.
- [x] `tests/conformance/test_cftt_sqlite_recovery.py`: SFT-01's known-gap test
      flipped to
      `test_sft01_the_header_journal_version_is_reported`, and the case's verdict
      in `CFTT_CASES` moved from partially to as expected.

## Phase 2: Implement

- [x] `_header_journal_facts` reads bytes 18–19 of the evidence file with a
      plain read-only `open("rb")`, and `_pragma_summary(con, path=path)` adds
      `journal_mode_source`, `header_journal_mode`, `write_version` and
      `read_version` to the `pragma` block. `journal_mode` keeps its meaning.

## Phase 3: Surfaces

- [x] `dfs_headless_cli/forensics.py::_journal_mode_line` prints one sentence
      when the header and the opened copy disagree, pinned by
      `test_the_cli_names_a_journal_mode_the_header_disagrees_with`.
- [x] `docs/USER_MANUAL.md` §4.4.2 names the fields and what each answers.

## Phase 4: Verify

- [x] `pytest tests/conformance tests/unit/test_forensics_sqlite_analyzer.py -q`
      — 42 passed, exit 0.
- [x] `ruff format`, `ruff check` and `ty check` on the two changed modules —
      clean, exit 0.

## Risks

- The header read is a separate read-only open of the path, not a PRAGMA on the
  copy: `PRAGMA main.journal_mode` would answer the same connection question.
- A truncated file (shorter than a header) returns `None`s; it does not raise.
