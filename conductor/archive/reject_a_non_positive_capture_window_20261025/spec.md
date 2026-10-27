# Feature Specification: Do not report a deauthentication that never ran

## Overview

`dfs/modules/exploitation/wifi/handshake.py:326` sets `deadline = start_time + timeout_s`;
the capture loop breaks on `if remaining <= 0` before the `if not deauth_sent:` block at
`:365`, and the fallback is `result.error = "Handshake not captured after deauth"`.
`--timeout` is a `float` with no range check, so `--timeout 0` is accepted and names a
cause that did not happen.

## Goals

- A non-positive capture window is refused at the CLI boundary.
- The failure message names a deauthentication only when one was actually sent.

## Scope

**In:** the `--timeout` option on `handshake-capture` and the failure wording in `dfs/modules/exploitation/wifi/handshake.py`.
**Out:** the deauth packet construction and the capture loop's timing.

## Acceptance criteria

- [ ] `--timeout 0` is rejected before the capture starts, with a message naming the window.
- [ ] A capture that fails without sending a deauth returns an error that does not mention one.
- [ ] `test_deauth_capture_uses_its_timeout_window` is extended with `timeout_s=0` and passes.
