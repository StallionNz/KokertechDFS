# Feature Specification: Untrusted inputs must be bounded

## Overview

`scan_archive_with_status` bounds how many archive entries it reads
(`dfs/modules/apk/secrets.py:191`, `max_files: int = 500`) and says so when it
stops (`dfs/modules/apk/secrets.py:228` records a `SecretScanTruncated`). It
does not bound how large one entry may be: `dfs/modules/apk/secrets.py:239`
calls `data = z.read(name)`, which decompresses the whole entry into memory.
`git grep -n "max_bytes\|getinfo\|file_size" dfs/modules/apk/secrets.py`
returns nothing.

An APK is untrusted input by definition. One deflated entry that expands to
several gigabytes exhausts the examiner's memory while scanning a suspect's
app, ending the run and the case in progress. The count cap reports itself; the
byte dimension does not exist (SCAN_REPORT_Dfs_20261021.md, F-3).

## Goals

- Bound every entry read in the secret scan by a stated byte ceiling, before the
  decompression allocates.
- Report a skipped oversized entry the same way the file-count cap reports
  itself, so a bounded scan never reads as a complete one.
- Keep the scan's existing output shape: a clean archive still scans every
  candidate entry and still reports `ok`.

## Scope

- **In:** entry reads inside `dfs/modules/apk/secrets.py`, the acquisition entry
  recorded for an entry that exceeds the ceiling, and the tests that pin both.
- **Out:** the DEX and pcap parsers; the `max_files=500` file-count cap; the
  device pull path; any change to `SecretScanResult`'s public shape beyond the
  acquisition entries it already carries.

## Acceptance Criteria

- [ ] A single `MAX_ENTRY_BYTES` ceiling is defined and enforced per entry, from
      the entry's declared size where available and from a bounded read where it
      is not.
- [ ] An entry over the ceiling is skipped, not decompressed, and recorded as an
      acquisition entry naming the entry, the ceiling and the declared size.
- [ ] A normal archive still scans every candidate entry and reports its matches
      unchanged.
- [ ] An archive that trips the ceiling reports a status that is not `empty`,
      and the existing 500-file behaviour and its truncation record are
      unchanged.

## Verification

- `pytest tests/unit/test_apk_secrets.py tests/unit/test_apk_secrets_truncation.py`
- A new test that builds an archive whose entry declares a size above the ceiling
  and asserts the skip record, with no allocation of that size.
- A control test that the same archive under the ceiling still returns its
  matches.
