# Feature Specification: Say the trail write failed instead of "Unexpected error"

## Overview

`dfs/core/cli_instrumentation.py:81` ends `DfsCommand.invoke` with
`except Exception:` → `raise click.ClickException(f"Unexpected error while running {ctx.command_path}")`.
Only `create_scope` is wrapped in `except AuditTrailError`
(`dfs_headless_cli/exploit/__init__.py:80`); `record_operation` calls such as
`dfs_headless_cli/exploit/wifi.py:293` are not, so a trail write that fails after a
successful action reaches the generic handler.

## Goals

- A failed audit-trail write is reported as what it is, and says that the action ran.
- The operator cannot read the message as "nothing happened" and repeat a
  deauthentication that already executed.

## Scope

**In:** the exception ladder in `DfsCommand.invoke` and the `AuditTrailError` type it does not name.
**Out:** the trail format itself, the per-command JSON write, and the logging of the traceback.

## Acceptance criteria

- [ ] A CLI test with a blocked case directory asserts `result.output` names the case write and does not contain "Unexpected error"; it contains "Unexpected error" today.
- [ ] The operation's own success/failure is still reported alongside the trail failure.
- [ ] `AuditTrailError` reaching Click keeps its message and its non-zero exit status.
