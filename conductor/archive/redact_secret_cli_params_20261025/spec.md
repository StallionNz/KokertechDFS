# Feature Specification: Redact secret-bearing CLI options before they are logged

## Overview

`dfs/core/cli_instrumentation.py:44` builds `params = {k: _safe_value(v) for k, v in (ctx.params or {}).items()}` and logs the result at `cli_start`; `_safe_value` truncates long strings but returns short ones verbatim. The unexpected-exception branch puts the same dict into `error_report.capture(..., extra={"params": params})`, whose `format_report` prints `Extra: {...}`. `--token` is declared at `dfs_headless_cli/intel.py:346`, `--password` at `dfs_headless_cli/intel.py:348` and `dfs_headless_cli/exploit/wifi.py:326`, so a live TAXII credential or a lab WiFi password reaches the terminal, any log the run feeds, and the error report the product invites users to file.

## Goals

- Record the fact that a secret option was supplied without recording its value.
- Cover the log line and the crash report with the same filter.

## Scope

**In:** the parameter record built in `dfs/core/cli_instrumentation.py` and its crash-report path.
**Out:** the option declarations themselves and any credential that is written to the case deliberately.

## Acceptance criteria

- [ ] `pytest tests/unit/test_cli_instrumentation.py -k redacts` — invoke a command with `--token <sentinel>` against a fake failure, then assert the sentinel is absent from `caplog.text` and from `format_report(capture(...))`.
- [ ] A non-secret parameter is still recorded with its value, so the log stays useful.
- [ ] No secret value appears in any test fixture committed for this track.
