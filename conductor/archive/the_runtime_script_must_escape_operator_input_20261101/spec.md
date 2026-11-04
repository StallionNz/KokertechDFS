# Feature Specification: The runtime script must escape operator input

## Overview

`memory_search` and `heap_dump` interpolated operator input into generated Frida
JavaScript inside single quotes. A pattern containing `'` produced a
`SyntaxError`, so `memory_search` reported `status: "warn"`, `timed_out: true`,
`hit_count: 0` — a broken script indistinguishable from a scan that ran out of
time — and a backslash silently changed the needle. `heap_dump` interpolated the
output path the same way.

Found as `ENHANCE-10` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Interpolate every operator-provided value as a JSON string literal.

## Scope

**In:** the two script templates in `dfs/modules/runtime/memory.py` (pattern,
pattern type, protection, output path).

**Out:** the Frida manager, the message protocol, and the result shape.

## Acceptance criteria

- [x] A pattern containing `'` appears in the generated script as its
      `json.dumps` literal, in both the assignment and the result message.
- [x] An output path containing `'` and backslashes appears as its `json.dumps`
      literal in `dumpHprofData` and both `send` calls.
