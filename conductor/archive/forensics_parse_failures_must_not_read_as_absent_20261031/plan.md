# Implementation Plan: A forensics parse failure must not read as absent evidence

**Track:** forensics_parse_failures_must_not_read_as_absent_20261031
**Source finding:** F-1 and F-4 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Reproduce the absence

- [x] Task: Add an artifact-registry regression in `tests/unit/test_forensics_registry_and_parsers_phase4.py` with a truncated `sms.json` beside valid `contacts.json`; assert `summary["failed_files"]` names the truncated file. Before the change it failed with `KeyError: 'failed_files'` (exit 1); the focused test then passed (exit 0).
- [x] Task: Add a timeline test over a case with a truncated `case_manifest.json` and one artifact whose payload does not decode; assert the report carries `manifest_error` and the valid sources still produce events. Before the change it failed with `JSONDecodeError` (exit 1); the focused test then passed (exit 0).
- [x] Task: Record both red states above: `KeyError: 'failed_files'` and `JSONDecodeError: Expecting value`, both exit 1.

## Phase 2: Give the registry an outcome per file

- [x] Task: Return a per-file result from `_records_for_spec` (`ok` / `empty` / `failed` plus `error`) instead of a bare list, and stop `iter_registered_artifacts` treating a failure as nothing to report.
- [x] Task: Carry `failed_files`, `truncated_scan` and the reached cap into `summary`, including the 40-item caps and the 1 MB skip. The cap regression first failed with `KeyError: 'truncated_scan'` (exit 1), then passed (exit 0).
- [x] Task: Keep the passing-artifact path unchanged for a file that is not the registry's format at all — only a candidate path the registry chose to read becomes a failure.

## Phase 3: Name a failed timeline source

- [x] Task: Change `discover_case_timeline_sources` to return `(sources, error)` and put `manifest_error` into the report.
- [x] Task: Give each source row a `status` (`ok` / `empty` / `failed`) and an `error`, and catch the payload decode per source at `dfs/modules/forensics/timeline.py:201` so one bad artifact cannot abort the report.
- [x] Task: Update the case-registration metadata and any pinned payload shape that lists the timeline source fields.

## Phase 4: Show it on the surfaces

- [x] Task: Print the failed count beside the artifact count in `dfs_headless_cli/forensics.py` and in the Python TUI callback, and say when the scan was capped; surface tests failed before the change and passed afterwards.
- [x] Task: State the same in the command's one-line summary, in the wording the recovery command already uses for `fragment_cap_reached`.

## Phase 5: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit -k "artifact_registry or timeline" -q`: 35 passed, exit 0. Also ran five affected forensics test files: 41 passed, exit 0.
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check`. `ruff check .` and `ty check` passed, exit 0; repository-wide `ruff format --check .` also passed, exit 0, after excluding the historical audit's quoted evidence from formatting.
- [x] Task: Conductor - User Manual Verification 'Forensics parse failure is not absent evidence' (Protocol in workflow.md). Confirmed by the user on 2026-11-03 after the three CLI checks below. Full suite `./.venv/Scripts/python.exe -m pytest -v --tb=no -p no:cacheprovider --timeout=120` passed, exit 0: 2364 passed, 11 skipped. Three CLI checks reproduce outside pytest against the gitignored fixture `.scratch/manual-verify/`, all exit 0: `dfs forensics parse --input-dir .scratch/manual-verify` prints `Parsed 1 artifact groups; 1 failed file(s)` and a `summary.failed_files` entry; `dfs forensics timeline --sms .scratch/manual-verify/sms.json` prints `Timeline incomplete: 1 failed source(s)` with `status: "failed"`; `dfs forensics timeline --case-dir .scratch/manual-verify/case` keeps `event_count: 1` while its `parsed_artifacts` row reads `failed` with the failed file and the reached cap. Awaiting user verification.

## Phase 6: Review follow-ups

- [x] Task: Report a later unreadable candidate in the same artifact family. `iter_registered_artifacts` stopped at the first readable candidate, so a truncated `broken_accounts.json` beside a valid `accounts.json` was never read. Red: `test_a_broken_sibling_file_is_reported_after_a_readable_one` failed with `failed_files == []`; green after the change, exit 0.
- [x] Task: Carry a saved parse report's own shortfall into the timeline. A `parsed_artifacts.json` whose `summary.failed_files` named unreadable evidence reached `build_timeline_report` as `status: "empty"` beside `event_count: 0`. The source row now reads `failed` with a reason naming the files and any capped scan; four regressions in `tests/unit/test_forensics_timeline.py` and `tests/unit/test_forensics_cli_commands.py`, red before the change (`status == "empty"`, CLI printed no failure line).
- [x] Task: Resolve a case-relative artifact path against the case root before reading it — a `forensics-parse` artifact registered by its own command is stored relative to the case and previously resolved against the process working directory, so the case-dir timeline test found `FileNotFoundError` with one valid record present.
- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit -q -k "forensics or timeline or tui_callback"`: 171 passed, exit 0.
- [x] Task: Write the reached caps as pairs rather than the summary's dict repr. The case-dir CLI printed `scan capped ({'app_data': 40, 'file_bytes': 1000000})` — a Python repr in a sentence an examiner reads. The reason now reads `scan capped (app_data=40, file_bytes=1000000)`; `test_a_capped_parse_report_is_named_in_the_timeline` now asserts the pairs and that no `{` reaches the text.

## Risks

- A loader handed a file that is legitimately not its format (a JSON parser given an XML file) must not turn a normal non-match into a failure; scope the failure to a candidate the registry selected by filename.
- New `summary` fields reach the case-registration metadata and the TUI payload; extend the pinned shapes instead of dropping fields, or a consumer that reads them will start seeing `KeyError`.
- Reporting a cap is not licence to raise it. The ceiling stays; only its disclosure changes.
