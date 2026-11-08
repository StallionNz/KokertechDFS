# Implementation Plan: Detect ALEAPP positively

**Track:** detect_aleapp_positively_20261109
**Source finding:** F-1 in SCAN_REPORT_Dfs_20261105.md (rank 12 of §8.4)

## Phase 1: Red tests — one stray file must not hide the others

- [x] Task: Fixture `sms.json` + `contacts.json` + a one-row `export.tsv`; assert
      `parse_directory_as_aleapp` yields the `sms` and `contacts` families as well as the
      `aleapp:tsv:export` artifact. Observed failing: only the TSV artifact.
- [x] Task: Assert the same summary reads `registry_artifact_count == 2`,
      `aleapp_imported_count == 1` and `artifact_count == 3`. Observed failing: the key did
      not exist and `artifact_count` was 1.
- [x] Task: A truncated `sms.json` beside the readable `contacts.json` and the stray TSV
      must name `sms.json` in `failed_files`. Observed failing: empty list.
- [x] Task: A LAVA directory with an unregistered `prefs.xml` must report it in `app_data`
      and must not report `_lava_data.json` there. Observed failing: `app_data` empty.

## Phase 2: Read every channel, not the first one

- [x] Task: Union the ALEAPP import with `iter_registered_artifacts` in
      `parse_directory_as_aleapp`, keeping the import's artifacts first.
- [x] Task: In `parse_forensics_directory`, derive the summary counts from the artifact list
      instead of calling the import a second time for the count alone.
- [x] Task: Drop the `looks_like_aleapp_output` early return in `parse_app_data_artifacts`;
      skip `_LAVA_JSON_NAMES` explicitly so ALEAPP's metadata is not previewed as app data.

## Phase 3: Verify

- [x] Task: `./.venv/Scripts/python.exe -m pytest tests/unit -k aleapp -q` plus
      `tests/unit/test_forensics_phase2.py tests/unit/test_forensics_artifact_parsers.py
      tests/unit/test_forensics_registry_and_parsers_phase4.py tests/unit/test_more_coverage.py
      tests/unit/test_analyze_evidence_failures.py` green; then `ruff check`,
      `ruff format --check` and `ty check` on the changed modules and the new test file.
- [x] Task: `scripts/check_track_registry.py`, `scripts/check_doc_paths.py` and
      `scripts/gen_repo_graph_map.py --check` exit 0; `CHANGELOG.md` records the change.
- [ ] Task: Conductor - User Manual Verification 'Detect ALEAPP positively' (Protocol in
      workflow.md)

## Risks

- The union raises `artifact_count` for any dump carrying both a TSV and registered files.
  That is the point — the old number was the dump's subset — but a consumer that compared it
  against a stored baseline sees a larger count, so the summary names both channels.
- `parse_app_data_artifacts` now reads ALEAPP dumps' stray JSON/XML. The two LAVA metadata
  names are skipped; the 40-file and 1 MB caps still bound the rest, and `truncated_scan`
  reports when they bite.
- `_lava_artifacts.db` is not app data and not a protobuf candidate (`.db` is in neither
  suffix set), so it stays out of both lists without a special case.
