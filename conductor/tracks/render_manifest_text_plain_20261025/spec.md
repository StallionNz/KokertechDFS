# Feature Specification: Render manifest text as plain text in the viewer

## Overview

`kokertechdfs/ui/manifest_viewer.py:129` builds `header = QLabel(f"{case_id}  \u2014  {title}" if title else case_id)` without `setTextFormat(Qt.TextFormat.PlainText)`. Qt's default `Qt::AutoText` switches a label to rich text when the string looks like markup, and rich text can reference `file:` image URLs. **The impact is not yet proven:** the missing fact is whether `QLabel`'s AutoText path treats this exact string as rich text in the shipped PySide6 build. Until that is measured, this track is `needs_validation` and carries no severity.

## Goals

- Establish whether a manifest title can drive rich-text rendering in any label fed from the manifest.
- If it can, force plain text on every such label.

## Scope

**In:** the labels in `kokertechdfs/ui/manifest_viewer.py` that display manifest values (title, examiner, category, path).
**Out:** labels that display fixed product strings, which cannot carry case data.

## Acceptance criteria

- [ ] An offscreen Qt test builds the header label with a title containing an `<img src=file:...>` tag and reports the label's effective `textFormat` before any change.
- [ ] After the fix, every manifest-fed label reports `Qt.TextFormat.PlainText` and displays the title verbatim.
