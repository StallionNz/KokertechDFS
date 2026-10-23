# Implementation Plan: Untrusted inputs must be bounded

Tracks the byte ceiling on archive entry reads in the APK secret scan
(SCAN_REPORT_Dfs_20261021.md, F-3).

## Phase 1: A byte ceiling on archive entry reads

- [x] Task: Write the failing test — an archive whose entry declares a size above
      `MAX_ENTRY_BYTES` is skipped and recorded, and a control archive under the
      ceiling still returns its matches.
- [x] Task: Read each candidate with `z.open(name)` and a bounded read against a
      single module-level `MAX_ENTRY_BYTES`, replacing `z.read(name)` at
      `dfs/modules/apk/secrets.py:239`; leave `max_files=500` and its
      `SecretScanTruncated` record untouched.
- [x] Task: Record every skipped oversized entry with `acquisitions.record(...)`
      naming the entry, the ceiling and the declared size, so the scan status is
      not `empty` when an entry was skipped.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: A byte ceiling on archive entry reads' (Protocol in workflow.md)

## Verification record (2026-10-21)

Implementation: `MAX_ENTRY_BYTES = 8 MiB` in `dfs/modules/apk/secrets.py`; an entry whose
declared `file_size` exceeds it is refused before the read, the read for everything else is
bounded to `MAX_ENTRY_BYTES + 1` through `z.open(name)` so an understated central directory
cannot widen the allocation, and either skip is recorded as `scan archive entry size cap` with
the entry name, the ceiling and the size. The file-count cap and its `SecretScanTruncated`
record are unchanged.

Checks run on 2026-10-21, all green:

- `pytest tests/unit/test_apk_secrets_bytes.py tests/unit/test_apk_secrets.py
  tests/unit/test_apk_secrets_truncation.py -q` → 14 passed.
- `pytest tests/unit tests/modules -m "not integration" -q` → exit 0.
- `ruff check .`, `ruff format --check .`, `ty check` → clean.
- The behavioural test (a 9 MiB entry whose first line carries an AWS key) fails against the
  previous `secrets.py` with `assert [SecretMatch(...)] == []` — the old code decompressed and
  matched the whole entry — and passes after the change.

Deviation from the spec: the ceiling is 8 MiB, not a configurable one. A configurable ceiling
would need a CLI surface and a case-level record of which value was used, and the point of the
track is that one stated number exists. The value is asserted by
`test_the_default_ceiling_is_a_stated_number` so changing it is a visible edit.

Manual verification still required: scan a real APK (a large game, whose `assets/` exceed 8 MiB
per entry) and confirm the report says the entry was skipped rather than producing a clean
result.

## Closure record (2026-10-24) — archived

Re-checked at the shipped ceiling with no constant monkeypatched, on an archive built outside the
repository:

- an `assets/big.txt` entry declaring 9,437,209 bytes → `matches=[]`, `status=failed`, one
  acquisition entry `scan archive entry size cap` naming the entry, the 8,388,608-byte ceiling and
  the declared size;
- the control entry under the ceiling → `['aws']`, `status=ok`, no acquisition errors.

The cited tests (`test_apk_secrets_bytes.py`, `test_apk_secrets.py`,
`test_apk_secrets_truncation.py`) are green, so the 500-file cap and its truncation record are
unchanged.

The manual checkpoint stays open: it asks for a real large APK, and the archive above is synthetic.
Recorded as an open limitation in `conductor/tracks.md`.
