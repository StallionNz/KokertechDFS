# Implementation Plan: The fragment cap must say it was reached

**Track:** the_fragment_cap_must_say_it_was_reached_20261030
**Source finding:** G-2 in `docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`
(CFTT SFT-03, CA-11)
**Landed:** `ef69502` closed G-1; this track's code and tests landed 2026-10-30.

## Phase 1: Tests first

- [x] `tests/unit/test_forensics_recovery.py`: a database with more fragments
      than the cap reports `fragment_cap_reached: true` and `max_fragments` equal
      to the cap — `test_a_fragment_cap_says_it_was_reached`.
- [x] The same file: a database with fewer fragments than the cap reports
      `false` (`test_a_scan_that_reaches_the_end_is_not_reported_as_capped`), and
      one with exactly the cap's worth reports `false` too
      (`test_a_scan_that_ends_exactly_at_the_cap_is_not_capped`).
- [x] `tests/unit/test_forensics_cli_commands.py`:
      `test_recover_names_the_fragment_cap_when_it_binds` requires the console
      line and both metadata fields; `test_recover_says_nothing_about_a_cap_that_did_not_bind`
      pins the other side; `test_the_tui_says_a_recovery_was_capped` drives the
      TUI callback with a 600-fragment database and the default 500 cap.
- [x] `dfs-tui/src/app/tests/result_view.rs`:
      `build_result_view_content_names_a_capped_recovery` and
      `build_result_view_content_does_not_call_an_uncapped_recovery_capped`.
- [x] `tests/conformance/test_cftt_sqlite_recovery.py`:
      `test_a_fragment_cap_says_it_was_reached` replaces the known-gap test and
      also asserts that an uncapped run of the same fixture reports `false`.

## Phase 2: Implement

- [x] Each source is asked for `max_fragments + 1`, and the loop stops at
      `> max_fragments`, so a source holding exactly the cap cannot hide whether
      the scan finished; `fragment_cap_reached` is that observation.
- [x] `summary` carries `max_fragments` and `fragment_cap_reached`;
      `truncated` keeps its byte-budget meaning.

## Phase 3: Surfaces

- [x] `_warn_if_fragment_capped` in `dfs_headless_cli/forensics.py`, beside the
      byte-budget warning; `recover_cmd` metadata records both fields.
- [x] The TUI callback's message names the cap and calls the result a sample,
      and its case metadata records both fields; the Rust TUI's fragment line
      says `stopped at the N-fragment cap; more remain`.

## Phase 4: Verify

- [x] `pytest tests/conformance tests/unit/test_forensics_recovery.py
      tests/unit/test_forensics_cli_commands.py
      tests/unit/test_forensics_sqlite_analyzer.py -q` — 66 passed, exit 0.
- [x] `cargo test --offline` in `dfs-tui` — 188 passed, exit 0.
- [x] `ruff format`, `ruff check` and `ty check` on the changed modules — clean.

## Risks

- The one-extra-fragment read does not change the returned list: at most
  `max_fragments` fragments are returned, and dedupe still runs before the slice.
- A run whose fragment count equals the cap is not reported as capped unless a
  fragment past the cap was actually seen.
