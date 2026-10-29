# Feature Specification: The fragment cap must say it was reached

## Overview

`dfs/modules/forensics/recovery.py` stops scanning at `max_fragments` (default
500, `--max-fragments` on the CLI) and reports `summary.fragment_count` equal to
the cap. `summary.truncated` describes only the byte budget (`--max-byte`), so a
capped run reports `truncated: false` and a fragment count that is
indistinguishable from a complete census of the database. Nothing in the payload
names the cap, and neither the console line nor the TUI panel mentions it.

NIST CFTT Federated Testing, SQLite module, SFT-03 (CA-11) asks a tool to report
*all* recoverable rows. The CFTT self-run in
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` passes SFT-03 only because
the run set a cap high enough not to bind, and records the invisibility of the
cap as gap **G-2**. This specification is that gap.

## Goals

- Report the cap in force and whether the scan stopped at it, in the engine
  summary, so a capped run cannot read as a census.
- Repeat it on every surface that shows the fragment count: the command, the
  TUI callback's message, the TUI panel's context lines and the artifact
  metadata recorded in a case.

## Scope

**In:** `summary` of `recover_deleted_records`, `dfs forensics recover` console
output and case metadata, `forensics.recover`'s TUI message and metadata, and the
Rust TUI's fragment line.

**Out:** raising the default cap or changing when fragments are deduplicated.
The cap stays 500 by default; what changes is that its effect is visible.

## Acceptance criteria

- [ ] `summary.max_fragments` is the cap in force and
      `summary.fragment_cap_reached` is a boolean.
- [ ] A scan that stopped at the cap reports `fragment_cap_reached: true`; a scan
      that reached the end of every source reports `false`, even when the number
      of fragments equals the cap exactly.
- [ ] `truncated` keeps its byte-budget meaning; the two limits are reported
      separately and neither implies the other.
- [ ] `dfs forensics recover` prints one line naming the cap and saying more
      fragments remain unscanned; the case metadata records both fields.
- [ ] The TUI says the same in its one-line message, and the Rust TUI's fragment
      line names the cap.
