# Feature Specification: One integrity verdict for both surfaces

## Overview

`dfs_headless_cli/report.py` printed seven summary lines the TUI's copy in
`dfs_headless_cli/_tui_callback_helpers.py` did not: external artifacts, the
audit trail and the case record among them — the three verdicts added by the
archived `the_record_verdict_must_reach_every_surface` fix. An examiner reading
`report.integrity` from the TUI therefore never saw that the audit trail was
broken. The TUI copy also indexed the summary directly, so a payload without a
key raised `KeyError` instead of printing what it had.

Found as `ENHANCE-6` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- One renderer, called by both surfaces.
- `.get` semantics throughout, with a missing summary still refused loudly.

## Scope

**In:** a new `render_integrity_text` in `dfs/modules/reporting/context.py`, and
the two thin wrappers that now delegate to it.

**Out:** the payload itself (`case_integrity_report`) and the HTML surfaces.

## Acceptance criteria

- [x] The TUI text carries `- External (outside the case):`, `- Audit trail:` and
      `- Case record:` for a case whose trail was broken.
- [x] Both surfaces produce the same string for the same payload.
- [x] A payload missing optional keys renders `0` / `unknown` instead of raising.
