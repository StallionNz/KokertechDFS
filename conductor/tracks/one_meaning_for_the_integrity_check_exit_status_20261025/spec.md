# Feature Specification: Give `report integrity --check` one meaning for exit 1, or document both

## Overview

`dfs_headless_cli/report.py:464` computes `code = 0 if verdict == "verified" else 2 if verdict == "invalid" else 1`, which maps `empty` and `unknown` to 1 as well. The archived spec names 1 for `unverified` only, while the same track's verification record in `conductor/tracks.md:41` says the command exits `0 / 1 / 2 for verified / empty / invalid`. A pipeline that gates on 1 meaning "the evidence is unverified" receives 1 for a case with no artifacts, or for a verdict the code did not recognise: the gate is safe, the diagnosis is wrong, which is the defect class this project keeps removing.

## Goals

- The command has one documented contract for exit 1, and the spec, the command help and the tracks table all state the same one.

## Scope

**In:** the exit-code branch in `dfs_headless_cli/report.py`, its help text, and the two documents that describe it.
**Out:** the verdict computation itself and the other `report` subcommands.

## Acceptance criteria

- [ ] `./.venv/Scripts/dfs.exe report integrity --case-dir <empty-case> --check; echo $?` prints the code the documents state for an empty inventory.
- [ ] The spec line, the command help and `conductor/tracks.md` agree on what each of 0, 1 and 2 means.
