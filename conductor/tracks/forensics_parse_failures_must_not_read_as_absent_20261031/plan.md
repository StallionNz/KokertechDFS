# Implementation Plan: A forensics parse failure must not read as absent evidence

**Track:** forensics_parse_failures_must_not_read_as_absent_20261031
**Source finding:** F-1 and F-4 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Reproduce the absence

- [ ] Task: Write a new artifact-registry test module under `tests/unit/` (the file does not exist yet) with a fixture directory holding a truncated `sms.json` beside a valid `contacts.json`; assert `summary["failed_files"]` names the truncated file. It must fail today because the registry returns `[]` at `dfs/modules/forensics/_artifact_registry.py:177` and skips the file at `:100`.
- [ ] Task: Add a timeline test over a case with a truncated `case_manifest.json` and one artifact whose payload does not decode; assert the report carries `manifest_error` and the valid sources still produce events. It must fail today because `_timeline_helpers.py:143` returns `[]` and `timeline.py:201` raises.
- [ ] Task: Record both red states in the phase log, with the failing assertion quoted.

## Phase 2: Give the registry an outcome per file

- [ ] Task: Return a per-file result from `_records_for_spec` (`ok` / `empty` / `failed` plus `error`) instead of a bare list, and stop `iter_registered_artifacts` treating a failure as nothing to report.
- [ ] Task: Carry `failed_files`, `truncated_scan` and the reached cap into `summary`, including the 40-item caps at `dfs/modules/forensics/_artifact_registry.py:144` and the 1 MB skip at `:216`.
- [ ] Task: Keep the passing-artifact path unchanged for a file that is not the registry's format at all — only a candidate path the registry chose to read becomes a failure.

## Phase 3: Name a failed timeline source

- [ ] Task: Change `discover_case_timeline_sources` to return `(sources, error)` and put `manifest_error` into the report.
- [ ] Task: Give each source row a `status` (`ok` / `empty` / `failed`) and an `error`, and catch the payload decode per source at `dfs/modules/forensics/timeline.py:201` so one bad artifact cannot abort the report.
- [ ] Task: Update the case-registration metadata and any pinned payload shape that lists the timeline source fields.

## Phase 4: Show it on the surfaces

- [ ] Task: Print the failed count beside the artifact count in `dfs_headless_cli/forensics.py` and in the Python TUI callback, and say when the scan was capped.
- [ ] Task: State the same in the command's one-line summary, in the wording the recovery command already uses for `fragment_cap_reached`.

## Phase 5: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit -k "artifact_registry or timeline" -q` and record the pass count.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`, and fix what they report rather than suppressing it.
- [ ] Task: Conductor - User Manual Verification 'Forensics parse failure is not absent evidence' (Protocol in workflow.md)

## Risks

- A loader handed a file that is legitimately not its format (a JSON parser given an XML file) must not turn a normal non-match into a failure; scope the failure to a candidate the registry selected by filename.
- New `summary` fields reach the case-registration metadata and the TUI payload; extend the pinned shapes instead of dropping fields, or a consumer that reads them will start seeing `KeyError`.
- Reporting a cap is not licence to raise it. The ceiling stays; only its disclosure changes.
