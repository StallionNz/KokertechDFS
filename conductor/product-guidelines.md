# Communication and Tone Guidelines

- Write for an examiner who may have to defend the output: state what the tool
  did, what it could not do, and what that means for the finding.
- **Never let an absence render as a result.** "No lock screen detected" and
  "could not read the lock settings" are different sentences and must never be
  printed as the same one.
- Distinguish success, partial success and failure in both UI text and logs.
  Partial is a first-class outcome, not a warning to be scrolled past.
- Explain the "why" before any destructive or device-mutating action (`su`
  probes, bootloader steps, wireless capture) — the operator is accountable for
  it, not the tool.
- No hedging adjectives in reports: say the number and the command that produced
  it.

# Privacy and Data Handling Principles

- **Offline by default.** No telemetry, no analytics, no background network
  calls. Threat-intel lookups (`VT_API_KEY`, `OTX_API_KEY`) are explicit opt-ins
  and are the only outbound path.
- **Evidence never leaves the workstation** unless the operator exports it.
- Secrets are loaded from `.env` via `pydantic-settings` (`dfs/core/secrets.py`)
  and are never written into case output, logs or reports.
- Credential-shaped strings in source are detector fixtures, not keys; do not
  add real keys, tokens or device identifiers to the tree.
- Case output is written under the case directory only — never into the
  installed package or the repository.

# Customization and Personalization Guidelines

- Prefer config keys over magic constants. A knob that exists in `dfs.toml`
  **must do something** — a documented control with no effect is worse than no
  control (see `dfs/core/rate_limiter.py`).
- Timeouts are policy, not litter: device operations should draw from a named,
  documented set rather than scattered literals (scan §5.3 found ten distinct
  timeout literals).
- Keep persisted configuration backward compatible; widening a result type is
  preferred over silently reusing an existing field.

# Development and Architecture Guidelines

- **The result type is the contract.** When acquisition can fail, the result
  model must be able to say so. Do not encode "failed" as an empty collection.
- Modular separation: acquisition (`dfs/core/`, `dfs/modules/*`) → domain
  decoding → presentation (GUI/TUI/CLI/report). Presentation never re-derives
  domain truth.
- One engine, five surfaces: a behaviour change in the engine must be reflected
  in what the GUI, TUI and CLI claim. The TUI action catalogue
  (`dfs-tui/src/app/catalog/`) is the single source of truth that the Python
  `action_field_specs.py` is generated from — never hand-edit the generated side.
- Keep the Python↔Rust surface honest: `dfs/dfs_core.pyi` and the Rust
  `#[pyfunction]` registrations must stay in exact sync (52/52 today).
- No unbounded subprocess. Every external tool invocation gets an explicit
  `timeout=` and a typed failure path.
- Tests before implementation; a track does not close while the suite is red.

# User Experience Guidelines

- **A failed action must say why and keep its own affordance.** If a button
  fails, the user keeps the ability to retry it; never remove the control as the
  error handler (see `kokertechdfs/ui/onboarding.py:377`).
- Long operations show progress and are cancellable; device operations must not
  freeze the GUI event loop.
- Accessibility is not optional: interactive widgets carry accessible names
  (`status_bar.py` does this correctly — follow it), and every user-facing path
  to help must resolve to a real document.
- Keyboard-first: F1 opens the module reference, and it must open a file that
  exists.
- Frozen builds must ship the documentation the GUI links to; if docs are
  missing at build time, the build should fail rather than ship a dead link.
