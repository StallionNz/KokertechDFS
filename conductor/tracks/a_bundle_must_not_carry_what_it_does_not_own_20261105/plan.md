# Implementation Plan: A bundle must not carry what it does not own

**Track:** a_bundle_must_not_carry_what_it_does_not_own_20261105
**Source finding:** F-14 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — a relative escape is verified and shipped

- [x] Task: Write the legacy-manifest helper this finding needs, beside the one in
  `tests/unit/test_external_artifact_verification.py`: an entry whose `path` is
  `../../<outside file>` rather than an absolute one, because that is the shape the
  existing test cannot produce and the shape `_stored_outside_case` misses. — The two
  helpers now share `_register_legacy_artifact(case_dir, recorded_path=…, source=…)`, and
  `_register_legacy_relative_escape` builds the path with `os.path.relpath`.
- [x] Task: Assert `case_evidence_inventory` reports that entry `external` with
  `current_sha256 is None`, and that `case_integrity_report` counts it external and
  does not call the case verified. It must fail today with `verified` and a hash of
  another case's bytes. — `test_a_relative_path_that_escapes_the_case_is_not_verified`
  and `test_the_report_does_not_verify_a_case_whose_entry_escapes`; both failed with
  `verified` / `external_count == 0`.
- [x] Task: Assert `export_case_bundle(..., include_registered_artifacts=True)` leaves
  the entry out of `included_paths` / `included_artifact_ids`, does not put its bytes in
  the zip, and names it in `outside_registered_artifacts`. It must fail today with the
  bytes inside the archive and no such key. —
  `test_the_bundle_omits_and_names_an_entry_that_escapes`; failed on `KeyError:
  'outside_registered_artifacts'`. All three live in the same file, so the spec's scope
  line names that one file rather than two.

## Phase 2: One containment rule for both readers

- [x] Task: Make `_stored_outside_case` resolve the path the caller joins and answer with
  `artifact_is_inside_case`, so the relative and absolute forms get one answer. Keep the
  existing docstring's point — a path the bundle cannot carry is not verified on the
  machine that wrote it — and extend it to say the `..` form is the same claim. — The
  function is now one expression over `_resolve_case_artifact_path`; `missing` still wins
  in the inventory because `case_evidence_inventory` only asks it about a path that
  exists.
- [x] Task: Import `artifact_is_inside_case` in `dfs/core/_case_reporting.py` from
  `dfs.core._case_artifacts` (no cycle: that module imports `_case_common`,
  `_case_models` and `_case_store`, never `_case_reporting`). — Added to the existing
  import of that module, no cycle.

## Phase 3: The bundle names what it refused

- [x] Task: In the registered-artifact loop, resolve the path through
  `_resolve_case_artifact_path` (the helper the inventory uses) and skip an entry that is
  not inside the case, appending `{"artifact_id", "path"}` to a new
  `outside_registered_artifacts` list — checked before the missing-file branch, because
  "outside" is the more specific fact and does not depend on the file existing. — Done;
  the loop no longer joins the path itself.
- [x] Task: Add the list to `export_payload` beside `missing_registered_artifacts`, so
  `export_metadata.json` names it. — `outside_registered_artifacts`, additive.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest
  tests/unit/test_external_artifact_verification.py tests/unit/test_export_bundle_output.py
  tests/unit/test_bundle_export_partial.py tests/unit/test_case_reporting_optimization.py
  tests/unit/test_case_record_sync.py -q`. — 73 passed, 3 skipped across the eleven files
  run (that list plus `test_case_event_chain.py`, `test_record_verdict_surfaces.py`,
  `test_report_partial_acquisition.py`, `tests/gui/test_bundle_export_filters.py`,
  `tests/gui/test_case_record_surface.py` and `tests/integration/test_export_integration.py`),
  exit 0.
- [x] Task: Exercise the user-facing path: build a case, hand-edit an artifact path to a
  `..` escape, and run the integrity report and the bundle export the CLI runs; confirm
  the status word, the `external_count`, and the zip's file list. — `.scratch/f14-check.py`
  built `CASE-F14` with one inside artifact and one `../other-case/evidence.bin` entry.
  `dfs report integrity --case-dir … --check` printed `case record: unverified` and the
  advisory naming artifacts stored outside the case, exit 1. `dfs case export
  --include-registered-artifacts --format json` returned
  `outside_registered_artifacts: [{'artifact_id': 'artifact-0002', 'path':
  '../other-case/evidence.bin'}]`, `included_artifact_ids: ['artifact-0001']`, and the zip
  held only `CASE-F14/evidence/capture.bin`.
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check`. — All exit 0.
- [ ] Task: Conductor - User Manual Verification 'A bundle must not carry what it does not
  own' (Protocol in workflow.md)

## Risks

- `_stored_outside_case` now resolves every relative path, and a symlinked evidence
  directory resolves outside the case root. That is the intended answer — the bundle
  carries the link, not the bytes — but a case that relied on a symlinked evidence root
  will start reporting `external`, so the changelog entry says so.
- An entry whose path does not exist must keep reporting `missing`, not `external`.
  R1 only decides entries that resolve outside the case; the missing branch stays first
  in `case_evidence_inventory` because a non-existent outside path has no bytes to ship.
- The new `outside_registered_artifacts` key is additive; `missing_registered_artifacts`
  keeps its exact meaning so no consumer's count changes silently.
