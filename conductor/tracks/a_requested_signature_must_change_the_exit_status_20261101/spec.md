# Feature Specification: A requested signature must change the exit status

## Overview

`report chain-of-custody --sign` and `report certify --sign` recorded
`signature.get("status")` in the artifact metadata and did nothing else with it.
`sign_report_file` answers `{"status": "unavailable", "reason": "gpg-not-found"}`
when GPG is absent, so both commands wrote an unsigned document, printed its
path and exited 0 — the exit code a script reads said "signed". The TUI twin
returned `ok: True` with the same message.

Found as `ENHANCE-3` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Refuse a `--sign` run that produced no signature, without losing the document.
- Keep the case trail truthful: the artifact is still registered, and its
  `signature_status` still says `unavailable` / `error`.
- Change the CLI's exit status and the TUI job's verdict, since that is what an
  operator or a wrapper believes.

## Scope

**In:** `dfs_headless_cli/report.py` (`chain-of-custody`, `certify`) and
`dfs_headless_cli/_tui_callback_report.py` (`report.chain_of_custody`).

**Out:** `sign_report_file`'s return contract, the verification path, and the
certification verdict codes (a broken case record still exits 2).

## Acceptance criteria

- [x] `chain-of-custody --sign` with no GPG exits 1 and names `gpg-not-found`;
      the log is written and its artifact says `signature_status: unavailable`.
- [x] `certify --sign` with no GPG exits 1 for the same reason, and a tampering
      verdict (2) still outranks it.
- [x] The TUI's `report.chain_of_custody` returns `ok: False` naming the reason
      while the document stays on disk.
