# Implementation Plan: Quote for the `su -c` wrapper, not only for a bare shell

**Track:** quote_for_the_su_wrapper_20261025
**Source finding:** SEC-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the command built from a path containing `"` splits into more arguments than intended.

## Phase 2: Fix

- [x] Replace the four `sh_quote` copies with one shared helper that emits a command passing the operands positionally (`su -c 'cp -- "$1" "$2"' sh <args>`), or that quotes each operand with `shlex.quote` and drops the double-quoted wrapper.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The copy still has to work through the device's `su` on Android shells that do not expand `$1`, so the positional form needs a fallback that is also parse-safe.

## Phase 1 record (2026-10-27): the wrapper ends at the first double quote

Reproduced by rebuilding the pre-fix shape with the old single-level helper and
the path `evidence/with"quote/$(id)`:

```python
pre_fix = f'su -c "cp {old_quote(remote)} {old_quote(target)} 2>/dev/null"'
```

`shlex.split(pre_fix)` does not merely mis-split it — it raises
`ValueError: No closing quotation`, because the wrapper's `"` closes at the quote
inside the path and the trailing `"` is then unbalanced. What the device shell
sees is four segments rather than one command:

```
|su -c |            <- the wrapper, closed early
|cp 'evidence/with| <- everything su -c actually receives as its script
|quote/$(id)' '/sdcard/dfs-tmp' 2>/dev/null|   <- extra argv for su
||
```

So root receives a truncated `cp` script, and the remainder — including the
unquoted `$(id)` — is parsed and expanded by the outer shell on the examined
device. That is the finding: the helper was correct one parse level below where
it was used.

## Phase 2 record (2026-10-27): one helper, quoted for both parses

`dfs/core/shell.py` is now the only implementation of the two-level rule:

- `shell_quote` — one POSIX parse (`shlex.quote`).
- `su_shell(script)` — quotes the *whole* script for the outer parse, so the
  outer shell hands `su -c` exactly one argument: `su -c 'cp -- … 2>/dev/null'`.
- `su_argv`, `su_cp_command`, `su_copy_command` (with its `cat` fallback),
  `su_remove_command` — built from quoted pieces, never from an interpolated
  double-quoted wrapper.

The positional form in this plan (`su -c 'cp -- "$1" "$2"' sh <args>`) was not
needed, so the risk above does not apply: nothing depends on `$1` being expanded.
The script reaches `su` as a single argument and the device's own `sh` expands it
normally, which is the same thing `su -c "…"` was doing — minus the second parse
the operands were never quoted for.

The five call sites named in the spec now share those builders:
`credentials/_passkey_exports.py` (keeps `sh_quote = shell_quote` for its
importers), `credentials/fido2.py` (which builds the `cp` that
`_passkey_exports` used to), `extraction/_browser_common.py` (keeps `_sh_quote`
because `extraction/browser.py` re-exports it), `extraction/messaging.py` and
`apk/device_pull.py`.

## Phase 3 record (2026-10-27)

`pytest tests/unit/test_sh_quote.py -k wrapper` selects four tests and passes:
the `cp` wrapper and the `cat` fallback parse to exactly the intended argv with
the hostile path, and `su_shell` hands `su` one script argument.

The call-site claim is a test rather than a comment:

- `test_every_call_site_uses_the_one_wrapper_helper` asserts the builder each of
  the five modules calls *is* `dfs.core.shell`'s (`su_copy_command`,
  `su_cp_command`, `su_remove_command`, `su_shell`, `shell_quote` identities),
  and that `messaging` has no helper of its own.
- `test_no_module_brings_back_its_own_quote_helper` scans every `dfs/**/*.py`
  for `def shell_quote` / `def _?sh_quote` and asserts the answer is
  `["core/shell.py"]`, so a second copy cannot reappear quietly.

Run: `pytest tests/unit/test_sh_quote.py` → 13 passed; the file plus
`tests/unit/test_browser_common_phase2.py`, `test_error_report.py`,
`test_cli_instrumentation.py`, `test_cli_smoke.py`,
`test_cli_registered_commands.py` and `test_action_registry_app_sweep.py` → 60
passed, exit 0. `ruff check`, `ruff format --check` and
`ty check dfs/ dfs_headless_cli/` clean.

Out of scope, as the spec says: the remaining `su -c "…"` literals in
`credentials/pin.py`, `extraction/location.py`, `extraction/media.py`,
`extraction/messaging.py` (`ls -1`), `_browser_extract_firefox.py`,
`forensics/snapshot.py`, `network/capture.py` and `exploitation/adb_tcp/shell.py`
interpolate constants or values validated at their own boundary
(`_validate_iface`, `_escape_path_for_sh`), not evidence-derived paths.
