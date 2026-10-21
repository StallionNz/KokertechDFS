# Evidence integrity the report can defend

## Overview

`case_integrity_report` computes two independent measurements of the same
evidence — an inventory that re-hashes every artifact (`dfs/core/_case_reporting.py:147`)
and a chain-of-custody payload — then publishes the chain's verdict as the case's
integrity status (`dfs/core/_case_reporting.py:259`). The chain is built and
verified inside the same function call, from hashes it computed moments earlier
(`dfs/modules/reporting/chain_of_custody.py:66`), so its `verified` verdict is a
statement about the chain's own construction and cannot fail when the evidence
changes. The result is a report that prints *Chain of custody: verified* beside a
`modified_count` of 1, on the one claim a forensic report is judged by.

## Problem and evidence

- **F-1 — the verdict is circular.** `build_chain_of_custody_payload` appends
  each entry with a hash it just computed and immediately calls
  `verify_chain_of_custody(entries)` on that list
  (`dfs/modules/reporting/chain_of_custody.py:66`). `case_integrity_report`
  takes `custody_chain_status` from that verdict (`dfs/core/_case_reporting.py:259`)
  while counting `modified` artifacts separately (`:244`); the two values are
  never compared. Proved by execution (report §10.1): after overwriting an
  artifact's bytes, the summary printed `1 verified`.
- **F-2 — the report hash does not cover the report's conclusions.**
  `_report_version_stamp` (`dfs/modules/reporting/html_report.py:1906`) hashes
  only `case_id`, `artifacts`, `evidence_inventory` and `integrity.summary`
  (`:1920`). Sections, timeline, job outcomes and recommendations are outside the
  digest, while the docstring promises a fingerprint over the report's
  evidence-bearing data. Conclusions can be edited and the published hash still
  matches.
- **F-3 — there is no single definition of a file hash.** `_sha256_file` exists
  four times with two signatures: `dfs/core/custody.py:47` and
  `dfs/core/_case_common.py:24` return `(digest, size)`;
  `dfs/modules/reporting/chain_of_custody.py:79` and
  `dfs/modules/runtime/booster.py:274` return a string. One of them returns the
  literal `"unreadable"` as a digest on `OSError` (`dfs/core/custody.py:55`), a
  value that string-compares equal for any two unreadable files. Any fix to F-1
  depends on which of the four answers "what is this file's hash".

## Requirements

- **R1** (F-1) `custody_chain_status` must be derived from the inventory
  statuses, not from the chain's internal verdict: any `modified` or `unreadable`
  artifact ⇒ `invalid`; any `missing` artifact ⇒ `unverified`; otherwise
  `verified`.
- **R2** (F-1) The chain's own verdict must remain available, under a separate
  key, so a reader can distinguish *the log is internally consistent* from *the
  evidence has not changed*.
- **R3** (F-1) The report advisory text must agree with the derived status; an
  `invalid` status must never be accompanied by "completed without detected
  artifact drift".
- **R4** (F-3) One `_sha256_file` helper, in `dfs/core`, with one signature and
  one error contract; the four call sites use it. An unreadable file raises (or
  returns an explicit failure value) rather than becoming the digest
  `"unreadable"`.
- **R5** (F-2) `report_content_hash` must either cover the rendered analysis
  payload (sections, timeline, job outcomes, recommendations) or the claim and
  its label must be narrowed to the artifact/inventory data it actually covers.
- **R6** (F-1, F-2) Both behaviours are pinned by tests that fail before the
  change: one for the tampered case, one for two reports that differ only in
  their sections.

## Acceptance criteria

- Tamper test (report §10.1, executed as the failing baseline):

  ```python
  from dfs.core._case_common import create_case_workspace
  from dfs.core._case_artifacts import register_case_artifact
  from dfs.core._case_reporting import case_integrity_report

  d = pathlib.Path(tempfile.mkdtemp()) / "case"
  create_case_workspace(case_dir=d, case_id="C-1", examiner="ex", title="t")
  f = d / "evidence" / "dump.bin"
  f.write_bytes(b"original evidence bytes")
  register_case_artifact(case_dir=d, path=f, category="evidence", source_command="pull")
  f.write_bytes(b"tampered evidence bytes")
  s = case_integrity_report(d)["summary"]
  print(s["modified_count"], s["custody_chain_status"])
  ```

  Expected after this track: `1 invalid`. Observed before: `1 verified`.
- Untouched case: same script without the rewrite prints `0 verified`.
- Chain verdict remains readable: `case_integrity_report(d)["custody_chain"]`
  still carries a verdict for the log itself, distinct from the summary status.
- F-3: `grep -rn "def _sha256_file" dfs/` returns exactly one path.
- F-2: two contexts differing only in `sections` either produce different
  `report_content_hash` values, or the stamp docstring and the report label no
  longer claim to cover conclusions.
- `pytest tests/unit -q` green; whole suite green before the track closes.

## Non-functional bounds

- The verdict must not require a second pass over the evidence: it is computed
  from the inventory that `case_evidence_inventory` already produced.
- Hashing cost is the bound to respect, not to guess: every integrity report
  re-reads every artifact, and this track must not add another full read. If a
  later change makes hashing more frequent, it needs its own measurement on
  multi-GB evidence.

## Out of scope

- Rewriting `load_case_manifest` into SQL projections (report §8.5: unmeasured,
  and not needed to fix the verdict).
- Bundling or signing the manifest, and any change to the authentication log
  (that is the case-bundle hardening track, F-4/F-17).
- The 184 smart-quote/punctuation hits (report §8.5: no compared string affected).
