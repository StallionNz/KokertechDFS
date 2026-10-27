# Feature Specification: Document `report integrity --check` in the shipped manual

## Overview

`docs/USER_MANUAL.md:950` shows `dfs --cli report integrity --case-dir "/cases/CASE-2026-001"` and says the command "flags any discrepancies". The `--check` flag — exit 0 for verified, 1 for the verdicts that are neither verified nor invalid, 2 for invalid, with the advisory on stderr — appears nowhere in `docs/`, and that manual ships inside the bundle as the Help / F1 surface. An examiner who follows the manual to verify a case for handover has no way to gate the step on a status, so the workaround the flag was added to remove persists.

## Goals

- The manual's integrity section shows the `--check` invocation and states what each exit code means.
- The documented command and the shipped command agree, including that `--check` writes and registers nothing.

## Scope

**In:** the integrity section of `docs/USER_MANUAL.md`.
**Out:** the CLI's flag behaviour and exit-code mapping themselves; this track documents the contract, it does not change it.

## Acceptance criteria

- [ ] `grep -n -- '--check' docs/USER_MANUAL.md` returns the integrity section, not nothing.
- [ ] The manual lists exit 0 / 1 / 2 beside the invocation, matching what `dfs_headless_cli/report.py` does today.
