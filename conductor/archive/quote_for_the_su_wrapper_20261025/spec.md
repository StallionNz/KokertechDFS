# Feature Specification: Quote for the `su -c` wrapper, not only for a bare shell

## Overview

`sh_quote` at `dfs/modules/credentials/_passkey_exports.py:25` returns a single-quoted string with embedded quotes escaped, which is correct for a bare shell. Every caller embeds that result inside a double-quoted wrapper — `f'su -c "cp {_sh_quote(remote)} {_sh_quote(tmp_remote)} 2>/dev/null || cat ..."'` — at `_passkey_exports.py:25`, `dfs/modules/extraction/_browser_common.py:48`, `dfs/modules/extraction/messaging.py:73`, `dfs/modules/credentials/fido2.py:137` and `dfs/modules/apk/device_pull.py:148`. A path containing a double quote ends the outer string, and the remainder is parsed as shell by root on the examined device: the escape helper promises safety one level above where it is used.

## Goals

- Pass the copy operands positionally so the shell grammar never sees evidence-derived text.
- Keep one quoting helper for the whole tree instead of four near-copies.

## Scope

**In:** the four `sh_quote` copies and their `su -c` call sites; a shared helper; the tests for the built command.
**Out:** the ADB invocation layer and the device-side `ls`/`pm path` interpolations, whose inputs are validated separately.

## Acceptance criteria

- [ ] `pytest tests/unit/test_sh_quote.py -k wrapper` — build the command for a remote path containing `"` and `$(id)`, parse it with `shlex.split`, and assert argv is exactly the intended `su`, `-c`, `cp`, path, target.
- [ ] A test asserts `sh_quote` is defined once and imported by all five call sites.
- [ ] The hostile path no longer produces a command whose parse differs from the intended one.
