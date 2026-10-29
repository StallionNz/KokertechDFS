# Feature Specification: The recovery totals must count the sidecars

## Overview

`dfs/modules/forensics/recovery.py` returns `summary.size_bytes` and
`summary.scanned_bytes`, and both describe the **main database file only**.
`_recovery_sources` puts the `-journal` and the `-wal` beside it into the scan,
and on a hard-stopped database those sidecars hold the work: in CFTT's SFT-03
WAL action the database is one page (4,096 bytes) and the `-wal` is 498,552 bytes
of the 502,648-byte evidence, supplying every recovered value. The summary
reported 4,096, so `scanned_bytes` understated what had been read by two orders of
magnitude, and a sidecar cut at `--max-bytes` left `truncated: false` while the
run was partial.

`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` §4 records this as its fifth
observation, "not a verdict". It is a defect: the field that says how much
evidence was read was wrong, which is the same class as G-2 — the tool did the
work and the payload did not say so.

## Goals

- `size_bytes` is the total size of every evidence file the scan opens: the
  database plus whichever of `-journal` and `-wal` exist beside it.
- `scanned_bytes` is the total those files were allowed to give, so an unbudgeted
  run reports `scanned_bytes == size_bytes` and a cut one reports less.
- `truncated` is true when **any** evidence file was cut at `--max-bytes`, not
  only the database.

## Scope

**In:** the `summary` of `recover_deleted_records`, the `--max-bytes` help text,
the manual's description of the totals, and the CFTT conformance case that pins
the budget.

**Out:** making `--max-bytes` a single budget shared across the files (it stays
per file, which is what the sidecar handling already did); adding per-file size
fields (the `sources` list already carries each file's `length` and `truncated`);
any change to which fragments are recovered.

## Acceptance criteria

- [x] A database with a `-journal` and a `-wal` reports `size_bytes` and
      `scanned_bytes` as the sum over all three files, and `truncated: false`
      when none was cut.
- [x] A sidecar cut at the budget makes the run partial: `scanned_bytes` is the
      sum of what each file was allowed to give and `truncated` is true.
- [x] A database with no sidecars reports exactly what it did before.
- [x] The conformance case that pins the budget sums its expectation from the
      files, so it cannot agree with a summary that counted one of them.
- [x] The command's help and the manual say the budget is per evidence file.
