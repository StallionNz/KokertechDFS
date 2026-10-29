# Implementation Plan: The fragment cap must say it was reached

**Track:** the_fragment_cap_must_say_it_was_reached_20261030
**Source finding:** G-2 in `docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`
(CFTT SFT-03, CA-11)

## Phase 1: Tests first

- [ ] `tests/unit/test_forensics_recovery.py`: a database with more fragments
      than the cap reports `fragment_cap_reached: true` and `max_fragments`
      equal to the cap.
- [ ] The same file: a database with fewer fragments than the cap reports
      `fragment_cap_reached: false`, and one with exactly the cap's worth of
      fragments reports `false` too — it was not cut short.
- [ ] `tests/unit/test_forensics_cli_commands.py`: `dfs forensics recover`
      prints the cap line, and the artifact metadata carries both fields.
- [ ] `tests/unit/test_tui_callback_action_matrix.py` (or the callback test that
      owns `forensics.recover`): the TUI message names the cap when it binds.
- [ ] `dfs-tui`: a unit test for the context line with a capped summary.
- [ ] `tests/conformance/test_cftt_sqlite_recovery.py`: the known-gap test flips
      to assert the new fields, and the report's SFT-03 evidence quotes them.

## Phase 2: Implement

- [ ] Ask each source for one fragment beyond the cap, so "more remain" is an
      observation rather than an inference from equality with the cap.
- [ ] Report `max_fragments` and `fragment_cap_reached` in the summary.

## Phase 3: Surfaces

- [ ] Console warning in `dfs forensics recover`, beside the existing byte-budget
      warning; case metadata in both the CLI and the TUI callback.
- [ ] TUI callback message; Rust TUI fragment line.

## Phase 4: Verify

- [ ] The covering unit tests, `tests/conformance`, `cargo test` in `dfs-tui`,
      then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The one-extra-fragment read must not change the returned list: the payload
  still holds at most `max_fragments`, and dedupe still runs before the slice.
- A source that cannot produce another fragment must not be retried, or a large
  database pays for the probe once per source.
