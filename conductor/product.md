# Product Vision

Dfs (KokertechDFS) is an **offline-first Android forensics and security-research
engine**. It acquires, decodes and reports on evidence from a physical Android
device — lock-screen state, credential artefacts, crypto-wallet keystores, APK
contents, network captures — entirely on the operator's workstation, with no
cloud transit.

The product exists so that a forensic examiner on an air-gapped lab machine can
produce a defensible report from a device that is in front of them, without
sending evidence to a service they do not control.

# Target Users

- **Forensic examiners / DFIR analysts** running acquisitions on air-gapped or
  restricted workstations, who must defend their output in a report or in court.
- **Android security researchers** doing static/dynamic analysis of APKs,
  Frida instrumentation and exploitation research against lab devices.
- **Lab operators** who install a frozen build on a workstation and never touch
  the source — for them the desktop GUI *is* the product.
- **Scripting/automation users** who drive the CLI or the PowerShell module from
  an existing case-management pipeline.

# Core Goals

- **Never claim a reading the tool did not make.** An acquisition that failed
  must be distinguishable from evidence that was absent. This is the product's
  central correctness property, and the driving constraint on every result type.
- **Stay offline and local.** No telemetry, no external calls by default;
  threat-intel lookups are opt-in and key-gated.
- **One engine, five operator surfaces.** The Python engine is the single source
  of behaviour; the GUI, Rust TUI, headless CLI, interactive menu and PowerShell
  module are views over it, and must not diverge in what they claim.
- **Reproducible builds and a green suite.** A verified artifact is the only
  artifact worth shipping; the native extension must match its declared Rust
  sources and the declared Python floor must actually run.

# Key Features

- **Evidence acquisition & extraction** — ADB-driven physical/logical pulls,
  case sealing, custody chain recording.
- **Forensics & investigation engine** — artefact correlation, timeline
  reconstruction, HTML/PDF executive reporting.
- **Credential recovery & cryptanalysis** — lock-screen state, `locksettings.db`,
  keystore analysis, PIN/gesture recovery paths.
- **Static & dynamic APK reverse engineering** — manifest/secret scanning,
  signature and code-signal analysis.
- **Frida dynamic instrumentation** — a vendored `frida-java-bridge` bundle used
  to instrument a running app.
- **Exploitation research modules** — Bluetooth/BLE, WiFi (WPS, handshake, rogue
  AP) and USB lock-bypass paths, all gated behind explicit opt-in.

# Technology Approach

- **Python 3.12+** engine (`dfs/`) driven by a **Rust native extension**
  (`dfs-core/`, crate `dfs_core`, built by **maturin**), with the Python↔Rust
  boundary declared in `dfs/dfs_core.pyi` and the Rust `#[pymodule]` — currently
  **52 symbols on each side, verified consistent**.
- **PySide6** desktop GUI (`kokertechdfs/`), **Rust TUI** (`dfs-tui/`, ratatui),
  **Click** headless CLI (`dfs_headless_cli/`), interactive menu, and a
  PowerShell module (`scripts/Dfs.psm1`).
- Structured types (`pydantic` / `pydantic-settings`) for config and results;
  structured logging (`structlog`).
- **PyInstaller** for the frozen Windows desktop build (`packaging/*.spec`).
- Strict separation between acquisition (I/O, device), domain logic (decoding,
  correlation) and presentation (GUI/TUI/CLI/report rendering).

# Non-Functional Requirements

- **Correctness of claims:** a result must express `ok` / `empty` / `failed`, so
  a partial acquisition can never render as a clean device.
- **Performance:** bounded, cancellable device operations. Every subprocess call
  to an external tool carries an explicit timeout; no unbounded child process.
- **Offline behaviour:** the tool must be fully functional with no network.
- **Test coverage:** the suite is the gate (1,718 passing Python tests and 1
  skipped on the declared 3.12 floor, 1,723 passed and 8 skipped unfiltered, plus
  288 Rust tests); new code ships with tests, and the suite must be green before
  a track is archived.
- **Packaging:** frozen builds must include the documentation the GUI links to,
  and must fail loudly rather than silently omitting it.
- **Platform:** Windows is the primary shipping GUI target; macOS and Linux are
  supported for the CLI/TUI and the Rust crates.

# Project Status

Conductor was initialized 2026-10-16 from the Project X-Ray scan
(`SCAN_REPORT_Dfs_20261016.md`). Track progress is tracked in
`conductor/tracks.md`; each track has its own plan/spec under
`conductor/tracks/` (active) or `conductor/archive/` (archived).

## Archived Tracks

All eight tracks from the 2026-10-16 scan are archived as of 2026-10-17.
[`tracks.md`](tracks.md) carries the verification record for each, and the
spec, plan and metadata travel with each archived directory.

Seven tracks from the 2026-10-20 scan (`SCAN_REPORT_Dfs_20261020.md`), in
execution order. All seven were completed and archived on 2026-10-21;
`conductor/tracks.md` carries the rank table and the verification record.

1. **Gates that measure nothing** — every gate inspects a real input and covers the shipped package
2. **Case bundle hardening** — a received bundle cannot read outside its case or lose audit records
3. **Evidence integrity the report can defend** — tampering makes the custody verdict fail
4. **Truncation and failure must not read as empty** — bounded or failed acquisition never publishes `empty`
5. **Exploitation claims that match what happened** — success requires evidence; simulations are labelled
6. **The interface stops claiming** — every GUI action that reports an effect performs it
7. **Surface parity for custody artifacts** — two custody actions produce one kind of registered artifact

## Active Tracks

Six tracks from the 2026-10-21 scan (`SCAN_REPORT_Dfs_20261021.md`, §9), in
execution order. `conductor/tracks.md` carries the rank table and the ordering
rationale.

1. **Passkey pull cleanup leaves device copies** — a failed pull leaves no copy of the passkey store on the examined device
2. **The record verdict must reach every surface** — every integrity surface reports the record verdict, and `report integrity --check` can fail on it
3. **Text-mined network evidence must not invent hosts** — an answer is attributed only where it was seen, and a cap says so
4. **Untrusted inputs must be bounded** — no archive entry is decompressed beyond a stated byte ceiling
5. **The audit trail shows what was written** — an unparsed line and an unreadable log are reported as states, never as events
6. **A case bundle must be self-contained** — a registered artifact lives inside the case or is refused by name