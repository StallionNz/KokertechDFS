# Implementation Plan: The runtime script must escape operator input

**Track:** the_runtime_script_must_escape_operator_input_20261101
**Source finding:** ENHANCE-10 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red tests

- [x] Task: Add two tests to `tests/unit/test_runtime_modules.py` that capture the generated source with a stub manager and assert the escaped literal is present and the single-quoted form is gone. Observed failing on both.

## Phase 2: json.dumps at every site

- [x] Task: Interpolate `pat`, `pattern`, `protection`, `pat_type` and `output_path` with `json.dumps` in both templates.

## Phase 3: Verify

- [x] Task: `tests/unit/test_runtime_modules.py` exit 0; `ruff`, `ruff format --check` and `ty` clean.

## Limitations

- The script is proven to be *well-formed* — the literal a JS parser reads is the
  operator's string — not that Frida accepts it: no device was attached, so no
  `SyntaxError` was reproduced end to end.
- `protection` is escaped as well, although the finding named three sites; it is
  interpolated into the same template from the same kind of input.
