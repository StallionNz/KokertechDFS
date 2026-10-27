# Feature Specification: Record an operation in the case even when its scope came from another manager

## Overview

`dfs/modules/exploitation/authorization.py:381` reads
`scope = self._scopes.get(scope_id)` and writes to the case only
`if scope is not None: self._record_operation_in_case(scope, record)`; there is no
other path from `record_operation` to the case store. A second process, or a manager
rebuilt after `reset_authorization_manager()`, therefore gets a normal result with
`case_event_id is None` and leaves no `exploit.operation` row — while the class
docstring promises the trail outlives the process.

## Goals

- An operation that ran is written to the case trail, or the call raises saying why
  it cannot be.
- A caller cannot receive a success-shaped record for an operation the case does not
  know about.

## Scope

**In:** the scope lookup in `record_operation` and the way a scope is rehydrated from a case.
**Out:** the in-process scope list, which stays as it is.

## Acceptance criteria

- [ ] `manager.record_operation(scope_id="not-mine", ...)` either writes an `exploit.operation` event or raises naming the unknown scope; today it appends in memory and returns with `case_event_id is None`.
- [ ] Recording for a known scope is unchanged.
- [ ] A test covers the cross-manager path, not only the same-manager path.
