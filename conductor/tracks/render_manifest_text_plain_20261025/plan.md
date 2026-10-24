# Implementation Plan: Render manifest text as plain text in the viewer

**Track:** render_manifest_text_plain_20261025
**Source finding:** NV-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Validate the missing fact

- [ ] Build the header label offscreen with a manifest title containing `<img src=file:...>` and record whether Qt renders it as rich text (inspect `textFormat()` and the label's size hint). This decides whether the track continues as a defect or is closed as not applicable.

## Phase 2: Fix

- [ ] Set `Qt.TextFormat.PlainText` on every label fed from manifest values, not only the header, so the control does not depend on Qt's auto-detection.

## Phase 3: Verify

- [ ] Re-run the offscreen test: the label is plain text and the title is displayed verbatim.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A label that intentionally shows styled text (a banner or a formatted status) must not be switched to plain text; scope the change to manifest-fed values.
