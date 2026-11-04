# Feature Specification: A substituted seal path must not read as verified

## Overview

`verify_artifact_seal` switched to a file of the same name beside the `.sig` when
the path recorded in the seal was gone, and then answered `verified` — a verdict
about a path the seal never named. Moving a case is not tampering, so the
fallback stays; the verdict now says which object was read.

Found as `ENHANCE-7` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Keep verification working for a moved case.
- Never answer `verified` for a substituted path; name both paths instead.

## Scope

**In:** `verify_artifact_seal` in `dfs/core/custody.py`.

**Out:** sealing, the envelope format, and the recorded-path field.

## Acceptance criteria

- [x] A seal whose recorded path exists verifies as `verified`.
- [x] A seal whose recorded path is gone but whose namesake sits beside the
      signature returns `verified-elsewhere` with `recorded_path` and
      `verified_path`.
