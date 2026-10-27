# Technology Stack

## Programming Language & Runtime

- **Python `>=3.12`** (`pyproject.toml`, `target-version = "py312"`) — the engine,
  GUI, CLI and tests. The floor is declared and must stay exercised: 3.12.10 is
  installed and `scripts/check_python_floor.py` runs the gate under it, green on
  2026-10-28: 2,189 passed, 4 skipped, 12 deselected on Python 3.12.10. The crash
  before it was the cyclic collector freeing Qt wrappers on a worker thread;
  `tests/gui/conftest.py` now collects on the event-loop thread after every test.
  See `AGENTS.md`.
- **Rust, edition 2021, stable toolchain** (`rust-toolchain.toml` pins
  `clippy` + `rustfmt`) — the native extension and the TUI.

## Core Frameworks & Libraries

### Python engine (`dfs/`, `dfs_headless_cli/`, `kokertechdfs/`)
- `click>=8.1` — headless CLI entry point (`dfs = dfs_headless_cli.main:cli`).
- `rich>=13.0` — terminal rendering.
- `jinja2>=3.1` — report templating (`dfs/templates/`).
- `pydantic>=2.0`, `pydantic-settings>=2.0` — config schema and `.env` secrets
  (`dfs/core/secrets.py`).
- `structlog>=23.0` — structured logging.
- `defusedxml>=0.7` — hardened XML parsing.
- **PySide6 `>=6.6`** — the desktop GUI (`kokertechdfs/`).
- Optional extras, all opt-in: `apk` (androguard), `frida` (frida-tools),
  `ml` (scikit-learn/numpy/joblib — held opt-in pending PYSEC-2024-277),
  `yara`, `threat-intel` (vt-py, OTXv2 — key-gated), `network` (scapy),
  `pdf` (xhtml2pdf), `pwsh` (click-pwsh).

### Rust crates
- `pyo3 = "0.28"` with `abi3` / `abi3-py312` — the Python↔Rust boundary.
- `ring`, `md-5`, `crc32fast`, `hex` — hashing/crypto primitives.
- `rusqlite` (bundled) — SQLite page/table access.
- `goblin`, `nom`, `regex`, `aho-corasick` — binary parsing.
- `yara-x` — YARA scanning.
- `rayon` — parallelism.
- `serde` / `serde_json` — the JSON result boundary.
- `socket2` — raw packet construction.
- `dfs-tui`: `ratatui 0.30` + `crossterm 0.29`, `arboard`, `signal-hook`, `toml`.

## Testing Framework & Tooling

- **Python:** `pytest` (`./.venv/Scripts/python.exe -m pytest`), with
  `pytest-mock`, `pytest-cov`, `pytest-timeout` (global `timeout = 120` in
  `pyproject.toml`), `pytest-asyncio` (`asyncio_mode = "auto"`), and `hypothesis`.
  Markers: `gui` and `integration`.
- **Rust:** `cargo test` — 289 `#[test]` functions (285 inline in `src/`, 4 in
  `dfs-core/tests/fuzz_corpus.rs`); the workspace run executes 288 of them and
  filters the one live-network test by name.
- **Fuzzing:** five `cargo-fuzz` targets in `dfs-core/fuzz/fuzz_targets/`
  (`parse_dex_header`, `sqlite_table`, `correlate`, `ipv4_header`,
  `pcap_analyze`) over 28 committed seeds; `cargo test --workspace` replays every
  seed through its entry point, and `.github/workflows/fuzz.yml` is the scheduled
  runner (never a pull-request gate). F-8's "no corpus and no runner" is closed.
  Running a target still needs Linux, since MSVC has no `-Zsanitizer=address` —
  see `dfs-core/fuzz/README.md`.
- Coverage `>= 80%` across `dfs`, `dfs_headless_cli`, `kokertechdfs`, enforced in
  CI (`--cov-fail-under=80`); measured 82% on 2026-10-20 over 32,540 statements,
  the same on 3.12 and 3.14.

## Static Analysis & Quality Gates

- **Python:** `ruff` (line-length 100, py312, with a documented ignore list),
  `ty` (type checking, with an explicit `allowed-unresolved-imports` list),
  `bandit` (`bandit.yaml`, `exclude_dirs: [tests]`), `pip-audit`.
- **Rust:** `cargo fmt --check`, `clippy` (`clippy.toml`), `cargo deny check`
  (`deny.toml`).
- **Status:** all of these run in `.github/workflows/ci.yml` on every push and
  pull request — `ruff check`, `ruff format --check`, `ty`, `pip-audit`, `pytest`
  (`integration` deselected), `cargo fmt --check`, `clippy -D warnings`,
  `cargo test` and `cargo deny check` — across CPython 3.12, 3.13 and 3.14.
  `bandit` gates at HIGH severity only, with the full low/medium report uploaded
  as an artifact. F-2's "configured, never run" is closed.

## Storage & Persistence

- Local filesystem and SQLite. Case data, sealed artefacts and custody records
  are stored under the case directory; configuration is `dfs.toml` plus a `.env`
  for secrets.

## Build, Packaging & System Integration

- **`maturin >= 1.9.4`** is the build backend for the `dfs` distribution
  (`[tool.maturin]` → `manifest-path = "dfs-core/Cargo.toml"`,
  `module-name = "dfs.dfs_core"`). Note `[build-system]` is currently declared in
  *both* `pyproject.toml` and `maturin.toml`.
- **`uv`** manages the environment (`uv.lock`, 143 packages);
  `[tool.uv] reinstall-package = ["dfs"]` forces a native rebuild on every sync
  (workaround for astral-sh/uv#11390). CI syncs with `--locked`, so a lock that
  no longer matches `pyproject.toml` fails the build instead of being silently
  re-resolved.
- **PyInstaller** specs: `packaging/dfs.spec` (engine CLI/TUI → `dist/dfs/`) and
  `packaging/kokertechdfs.spec` (GUI → `dist/kokertechdfs/`). Both bundle the
  `docs/` directory the GUI links to (`USER_MANUAL.md`, `MODULES_REFERENCE.md`)
  and fail the build if it is missing, rather than shipping a dead Help link.
- The GUI package has its own `kokertechdfs/pyproject.toml`.
- **Version control:** a local Git repository since 2026-10-20 (branch `main`,
  whole-tree baseline commit, no remote), so `.gitattributes` normalisation
  applies: blobs are stored LF and `*.ps1`/`*.psm1`/`*.bat`/`*.cmd` check out
  CRLF. Build output (`dist/`, `target/`, `.venv*/`) and local agent state are
  ignored; see `conductor/tool_use_rules.md`.
