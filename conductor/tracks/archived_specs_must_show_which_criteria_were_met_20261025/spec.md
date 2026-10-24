# Feature Specification: Show which archived acceptance criteria were actually met

## Overview

Five archived tracks from the 2026-10-21 scan — the record verdict, the audit trail, untrusted inputs, text-mined network evidence, and passkey cleanup — still list every acceptance criterion as `- [ ]`. Each of those tracks has `"status": "completed"` in its `metadata.json` and a `## Closure record (2026-10-24)` in its plan stating that every criterion was re-checked against the live tree. Only `a_case_bundle_must_be_self_contained_20261021/spec.md` uses `[x]`, and `conductor/workflow.md` says a plan's checkboxes are marked as tasks complete. The consequence is that a criterion the closure record exercised cannot be told from one that was quietly dropped, so a later regression has no ticked baseline to diff against.

## Goals

- Every archived criterion that the closure record verified reads `- [x]`.
- Any criterion that is genuinely open stays unticked and points at the plan's limitations section that records it.

## Scope

**In:** the `spec.md` acceptance-criteria lists of the five archived tracks named above.
**Out:** the archive's plans, closure records and metadata, and any product code — this track records what was already proven, it does not re-prove it.

## Acceptance criteria

- [ ] `grep -c '^- \[x\]' conductor/archive/*/spec.md` is non-zero for the five tracks listed, not only the bundle track.
- [ ] Every ticked criterion has a matching line in that track's closure record or plan that names how it was verified, and every unticked one names where its limitation is recorded.
