# Implementation Plan: The PowerShell fallback must be tokens

**Track:** the_powershell_fallback_must_be_tokens_20261101
**Source finding:** ENHANCE-4 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add `tests/unit/test_powershell_module.py`: a temp `python.cmd` records its argv, `pwsh` imports the real module with that directory as the whole of PATH, and `Invoke-Dfs -Arguments @('device','list')` runs. Observed failing: `The term 'python -m dfs' is not recognized`.
- [x] Task: Skip (never pass) when `pwsh` is not installed, so a runner without PowerShell reports the gap.

## Phase 2: Tokens, not a sentence

- [x] Task: `Get-DfsCommand` returns a token array, with the leading comma that stops PowerShell unrolling a one-element array to a bare string.
- [x] Task: Add `Invoke-DfsExec`, which splits element 0 from the prefix and splats both plus the caller's arguments — the pattern `scripts/test-completion.ps1:75` already uses.
- [x] Task: Route `Invoke-DfsJson`, `Get-DfsSubcommands` and `Invoke-Dfs` through it, and split `$Command` on whitespace before adding `--format json`.

## Phase 3: Verify

- [x] Task: `tests/unit/test_powershell_module.py` exit 0.
- [x] Task: Smoke-test the installed path in `pwsh` with `.venv/Scripts` on PATH: `Get-DfsSubcommands` returns `actions, ai, analyze, apk, case, crack`; `Get-DfsDevice` returns 0 rows and exits 0.
