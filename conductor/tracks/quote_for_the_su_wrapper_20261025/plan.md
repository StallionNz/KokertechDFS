# Implementation Plan: Quote for the `su -c` wrapper, not only for a bare shell

**Track:** quote_for_the_su_wrapper_20261025
**Source finding:** SEC-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the command built from a path containing `"` splits into more arguments than intended.

## Phase 2: Fix

- [ ] Replace the four `sh_quote` copies with one shared helper that emits a command passing the operands positionally (`su -c 'cp -- "$1" "$2"' sh <args>`), or that quotes each operand with `shlex.quote` and drops the double-quoted wrapper.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The copy still has to work through the device's `su` on Android shells that do not expand `$1`, so the positional form needs a fallback that is also parse-safe.
