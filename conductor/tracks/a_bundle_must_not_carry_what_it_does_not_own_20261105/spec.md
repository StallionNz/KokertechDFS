# Feature Specification: A bundle must not carry what it does not own

## Overview

Two readers join an artifact's recorded path onto the case directory and then treat
the result as evidence of this case:

- `case_evidence_inventory` (`dfs/core/_case_reporting.py:147-160`, joined at `:177`)
  hashes it and reports `verified` when the recorded hash matches.
- `export_case_bundle` (the registered-artifact loop, `:780-800`) writes it into the
  zip under this case's name.

Neither asks whether the joined path is still inside the case. The check that should
answer that already exists — `artifact_is_inside_case`
(`dfs/core/_case_artifacts.py:20`), documented as "the one test both registration and
the report writers use before treating a file as part of the case bundle" — and it is
called by registration and by the CLI writers, but by neither reader.

`_stored_outside_case` (`:152-166`) is the guard that was meant to cover the inventory,
and it cannot fire for a relative path: it returns `False` immediately when
`pathlib.Path(artifact.path)` is not absolute. A manifest holding
`"path": "../../other-case/evidence.bin"` is therefore joined to the case, hashed,
compared against a recorded hash, and reported `verified` inside a case that does not
contain those bytes. The same entry is then written into the bundle.

Registration refuses such a path today (`ArtifactOutsideCaseError`), so the entry can
only come from an edited or legacy manifest — which is precisely the threat model the
case-record docstrings describe, and the same one the landed
`keep_evidence_copies_inside_the_case` and `a_case_bundle_must_be_self_contained`
tracks were written against.

This is finding F-14 in `SCAN_REPORT_Dfs_20261105.md`, rank 5 of 25.

## Goals

- A recorded path that resolves outside the case is not hashed, not called `verified`
  and not zipped, whatever form the path takes.
- An entry that is genuinely inside the case keeps verifying exactly as it does now.
- The bundle says which entries it left out, and why, rather than silently shrinking.

## Scope

**In:** `_stored_outside_case` and `case_evidence_inventory` in
`dfs/core/_case_reporting.py`, the registered-artifact loop in `export_case_bundle`, the
`export_metadata.json` key that names what was left out, and the tests in
`tests/unit/test_external_artifact_verification.py`.

**Out:** registration, which already refuses these paths; the absolute-path case, which
the landed F-10 track (`test_external_artifact_verification.py`) already reports
`external`; `case_chain_of_custody_items`, which names a resolved path but makes no
integrity claim about it (recorded as a limitation); the GUI and CLI surfaces, which
render whatever status the inventory reports.

## Requirements

- **R1 (F-14a):** `_stored_outside_case` resolves the path it is asked about — for a
  relative path, the one the join produces — and answers `True` when that resolution is
  not inside the case. It uses `artifact_is_inside_case`, the documented rule, rather
  than a second copy of the containment test.
- **R2 (F-14b):** an artifact whose path resolves outside the case is reported with the
  existing `external` status, is not hashed, and is counted by the integrity report's
  `external_count`, so the verdict does not call the case verified.
- **R3 (F-14c):** `export_case_bundle` omits such an artifact from the archive and names
  it in `export_metadata.json` under `outside_registered_artifacts`, beside the existing
  `missing_registered_artifacts`, because an omitted exhibit the bundle does not name is
  a silent shrinkage.

## Acceptance criteria

- [x] A legacy manifest entry with a relative `..` path pointing at a file outside the
  case reports `status == "external"`, `current_sha256 is None`, and is absent from
  `included_paths` / `included_artifact_ids` after `export_case_bundle(...,
  include_registered_artifacts=True)`; it is named in `outside_registered_artifacts`.
  It fails today with `verified` and the bytes in the zip. —
  `test_a_relative_path_that_escapes_the_case_is_not_verified` and
  `test_the_bundle_omits_and_names_an_entry_that_escapes` (2026-11-05).
- [x] `case_integrity_report` counts it as external and does not return
  `case_record_status == "verified"` from it. —
  `test_the_report_does_not_verify_a_case_whose_entry_escapes`; the CLI run below exits 1
  with `case record: unverified`.
- [x] An artifact inside the case still verifies, and an absolute outside path still
  reports `external` — the two behaviours the landed F-10 track pins. — Both existing
  tests stay green.
- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_external_artifact_verification.py
  tests/unit/test_export_bundle_output.py tests/unit/test_bundle_export_partial.py
  tests/unit/test_case_reporting_optimization.py -q` is green. — Plus the six adjacent
  files that read the inventory or export a bundle: 73 passed, 3 skipped, exit 0.
- [x] `CHANGELOG.md` `## [Unreleased]` records that a manifest path escaping the case is
  no longer verified inside it or shipped in its bundle. — Under `### Fixed`, including
  the symlinked-evidence consequence and the exit status of `report integrity --check`.

## Limitations recorded

- `case_chain_of_custody_items` still names the resolved path of such an entry. It makes
  no integrity claim about the file, and `a_seal_must_name_what_it_checked` (F-15) is the
  track that owns what the exhibit says about a file it cannot present.
- The bundle's `summary` and `graph` are built from the manifest, so an escaping entry
  still appears as lineage. It is named in `outside_registered_artifacts` and absent from
  `included_artifact_ids`; changing the summary's counts would change what the summary
  means for every case, which is outside this finding.
