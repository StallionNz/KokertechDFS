# Implementation Plan: Redact secret-bearing CLI options before they are logged

**Track:** redact_secret_cli_params_20261025
**Source finding:** SEC-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the sentinel param appears in the captured log and in the formatted crash report.

## Phase 2: Fix

- [x] Add a key filter in the caller of `_safe_value` that replaces the value of any parameter matching `password|passwd|token|secret|api_key|key` with `"***"` for the record only, leaving execution with the real value.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Over-broad name matching could redact an innocuous parameter such as a case id; keep the pattern anchored to credential-shaped names and test the non-secret case.

## Phase 1 record (2026-10-27): both records carried the value

Reproduced against the code as it stood (`_safe_value` truncating, no key
filter), with the filter bypassed so the pre-fix behaviour is observable:

```
BYPASSED: cli_start params = {'token': 'SENTINEL-NOT-A-REAL-CREDENTIAL', 'case_id': 'C-1'}
BYPASSED: sentinel in log  = True
BYPASSED: sentinel in report = True
           Extra     : {'params': {'token': 'SENTINEL-NOT-A-REAL-CREDENTIAL', 'case_id': 'C-1'}}
```

`SENTINEL-NOT-A-REAL-CREDENTIAL` is a fixture string, not a credential: no real
value is committed for this track.

## Phase 2 record (2026-10-27): redacted in both records, and only when supplied

`dfs/core/cli_instrumentation.py`:

```python
_SECRET_PARAM_RE = re.compile(
    r"password|passwd|passphrase|token|secret|api[_-]?key|psk|\bkey\b|\bpin\b",
    re.IGNORECASE,
)
```

`_redact_params` applies it once, and both records use the result: the
`cli_start` event's `params` and `extra={"params": params}` on the crash report
that `format_report` renders. Execution is untouched — `ctx.params` is redacted
into a copy, so the command still receives the real credential.

Two corrections to the plan above, both found by writing the tests:

- **`--pin` is a credential too.** `exploit bluetooth --pin` (pairing PIN) and
  `exploit wifi wps --pin` (WPS PIN) were outside the pattern the plan listed, so
  both values were still logged verbatim. `pin`, `passphrase` and `psk` are now
  in the alternative list; `\b` keeps them from matching `pinned`, and the
  `\bkey\b` branch still refuses to match `label_key`/`gpg_key_id` (asserted by
  `test_a_key_that_names_a_label_is_not_treated_as_a_credential`).
- **A secret that was never supplied was recorded as if it had been.** The first
  implementation wrote `"***"` for every secret-named parameter regardless of
  value, so `dfs intel taxii --api-root-url …` with no `--token` logged
  `token: '***'` —
  identical to a run that did supply one. That is the failed-versus-empty mistake
  this project exists to avoid, one layer down: the record must say *whether* a
  credential was passed. `None` now stays `None`, and only a supplied value
  becomes `"***"`.

## Phase 3 record (2026-10-27)

`pytest tests/unit/test_cli_instrumentation.py -k redacts` → 2 passed:
`test_the_cli_log_redacts_secret_options` asserts the whole `cli_start` params
dict (`token`/`password`/`pin` → `***`, `case_id` → `C-1`) and that the sentinel
appears nowhere in the recorded events; `test_the_crash_report_redacts_secret_options`
runs the real `capture` and asserts `format_report` shows `'token': '***'`, keeps
`'case_id': 'C-1'` and contains no sentinel. The non-secret case is its own test
(`test_a_non_secret_option_keeps_its_value`), and the whole file is 4 passed.

The user-visible surface was exercised, not just the unit test:

```bash
dfs intel taxii --api-root-url https://example.invalid/x \
  --token TOKENSENTINEL --password PWSENTINEL
```

```
[info] cli_start command='dfs intel taxii' params={'api_root_url': 'https://example.invalid/x',
       'token': '***', 'password': '***', ...}
```

No sentinel in the emitted line. Note that Click's own usage errors are outside
this filter (they quote the offending option value, and no secret option here has
a validator), and that `device_serial` stays in the report deliberately — a
serial is an identifier the report needs, not a credential.

Run: `pytest tests/unit/test_cli_instrumentation.py tests/unit/test_error_report.py tests/unit/test_cli_smoke.py tests/unit/test_sh_quote.py` → 60 passed with the rest of the covering set, exit 0; `ruff check`, `ruff format --check` and `ty check dfs/ dfs_headless_cli/` clean.

The old spy-based test in `tests/unit/test_error_report.py` was moved here and
replaced with assertions on what the logger and the report actually render; that
file now says where the tests went.
