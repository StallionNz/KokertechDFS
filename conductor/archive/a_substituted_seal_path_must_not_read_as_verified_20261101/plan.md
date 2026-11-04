# Implementation Plan: A substituted seal path must not read as verified

**Track:** a_substituted_seal_path_must_not_read_as_verified_20261101
**Source finding:** ENHANCE-7 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add `test_a_seal_verified_beside_the_signature_is_not_verified` to `tests/unit/test_custody_sealing.py`: seal `a/x.bin`, move the file and the seal into `moved/`. Observed failing: `verified` for a path the seal never named.

## Phase 2: Say which path was verified

- [x] Task: Track the substitution in `verify_artifact_seal` and return `verified-elsewhere` with both paths; keep `verified` for the recorded path.

## Phase 3: Verify

- [x] Task: `tests/unit/test_custody_sealing.py` exit 0 (the roundtrip, tamper, unreadable and wrong-key cases unchanged).
