# Feature Specification: Detect ALEAPP positively

## Overview

`parse_directory_as_aleapp` (`dfs/modules/forensics/artifacts.py:66`) read a dump through
**one** channel, chosen by a guess:

```python
rows = imported.get("artifacts") or iter_registered_artifacts(input_dir, failed_files=failed_files)
```

The `imported` fallback was `{"artifacts": []}` when `looks_like_aleapp_output`
(`aleapp_compat.py:22-29`) said the directory was not ALEAPP output, and that function calls
any directory holding any file whose suffix is `.tsv` ALEAPP output. So a dump with
`sms.json`, `contacts.json` and one unrelated `.tsv` took the TSV branch; the TSV yields at
least one row, the registry never ran, and the two Android families vanished from
`artifacts` **and** from `failed_files`. `artifact_count` then read as the dump's whole
content. This is finding F-1 in `SCAN_REPORT_Dfs_20261105.md`.

The same short-circuit had two more venues, both fed by the same guess:

- `parse_app_data_artifacts` (`dfs/modules/forensics/_artifact_registry.py:139-158`) returned
  empty lists for a directory that looks like ALEAPP output, so every unregistered `.json`,
  `.xml` and protobuf in such a dump was dropped from `app_data`/`protobuf_files` without a
  word — not even counted as an oversized file.
- `parse_forensics_directory` (`artifacts.py:102`) computes `aleapp_import` from the same
  guess and then calls `parse_directory_as_aleapp`, which guesses again.

A guess cannot be made reliable in both directions. A stricter detector (a LAVA marker, or
a TSV header matching a known family) fixes this fixture but reads a real ALEAPP export
whose headers it does not recognise as *not* ALEAPP output, which loses that export
silently instead — the same defect with the sign flipped. What is wrong is not the detector,
it is that one channel's answer decides whether the other channel is read at all.

## Goals

- Every file the engine knows how to read is read, whether or not some other file in the
  dump resembles an ALEAPP export.
- The summary says which channel produced how many artifacts, so a reader can tell that both
  ran and what each found.
- A registered artifact that cannot be decoded is named in `failed_files` even when the dump
  also holds a TSV or a LAVA marker.

## Scope

**In:** `parse_directory_as_aleapp`, `parse_forensics_directory` and
`parse_app_data_artifacts`, plus the `_LAVA_JSON_NAMES` skip they need so ALEAPP's own
metadata is not re-read as app data.

**Out:** how a TSV is parsed, how a family is inferred, `looks_like_aleapp_output` itself
(see the decision below), the `import-aleapp` command's refusal of a directory with no
ALEAPP marker, and the timeline/report surfaces, which read whatever `artifacts` holds.

## Requirements

- **R1:** `parse_directory_as_aleapp` returns the ALEAPP import's artifacts **and** the
  registered artifacts, in that order (`artifacts.py:80-87`). Neither channel's emptiness
  suppresses the other.
- **R2:** `failed_files` collects a broken registered candidate even when the ALEAPP import
  produced rows.
- **R3:** `parse_app_data_artifacts` no longer returns early for ALEAPP output; it skips
  ALEAPP's own metadata (`_lava_data.json`, `lava_data.json`) and reads everything else.
- **R4:** `parse_forensics_directory`'s summary carries `registry_artifact_count` beside
  `aleapp_imported_count`, so `artifact_count` is explained rather than asserted.

## Acceptance criteria

- [ ] A fixture with `sms.json`, `contacts.json` and a one-row unrelated `export.tsv` yields
  an `android-sms` and an `android-contacts` artifact **and** the `aleapp:tsv:export` one.
  It fails today with the TSV artifact alone.
- [ ] The same fixture's summary reads `registry_artifact_count == 2`,
  `aleapp_imported_count == 1`, `artifact_count == 3`.
- [ ] A truncated `sms.json` beside a readable `contacts.json` and a stray `.tsv` names
  `sms.json` in `failed_files`. Today the list is empty.
- [ ] A LAVA directory holding an unregistered `prefs.xml` reports it in `app_data` and does
  not report `_lava_data.json` there. Today `app_data` is empty.
- [ ] `./.venv/Scripts/python.exe -m pytest tests/unit -k aleapp -q` plus
  `tests/unit/test_forensics_phase2.py`, `test_forensics_artifact_parsers.py`,
  `test_forensics_registry_and_parsers_phase4.py`, `test_more_coverage.py` and
  `test_analyze_evidence_failures.py` are green.
- [ ] `CHANGELOG.md` under `## [Unreleased]` records the behaviour change.

## Decision recorded

**Read both channels instead of tightening the guess.** The report proposes positive ALEAPP
detection. That fixes this fixture and breaks the mirror case: an ALEAPP export whose TSV
headers are unfamiliar would be classified as not-ALEAPP and its rows dropped, so the same
class of silence survives with the branch reversed. A union cannot lose a channel, needs no
detector to be right, and keeps `.tsv` support — which the report's Pass C explicitly says
must never be dropped. The guess still decides *whether* the ALEAPP import runs; it no longer
decides whether the registry runs. `import-aleapp` keeps refusing a directory with no ALEAPP
marker, because there it is a statement about the export the operator named.
