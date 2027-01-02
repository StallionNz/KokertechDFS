<!-- GENERATED FILE — DO NOT EDIT BY HAND.
     Source of truth: the tree itself (Python imports, Rust `use` edges).
     Regenerate: ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py
     Drift check: ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py --check -->

# Repository Graph Map — Dfs

Structural map of this repository, generated from the tree: Python imports parsed
with `ast`, Rust `use` edges matched by regex. Counts are files and non-blank,
non-comment lines.

- **Python**: 654 modules under `dfs`, `dfs_headless_cli`, `kokertechdfs`, `tests`, `scripts` · 130,095 lines
- **Rust**: 111 files in `dfs-core`, `dfs-tui` · 23,188 lines
- **Skipped** (build output, vendored tooling, historical scans): `.agents`, `.git`, `.scratch`, `.venv`, `.venv-312`, `__pycache__`, `build`, `dfs_core.egg-info`, `dist`, `kokertechdfs.egg-info`, `node_modules`, `target`, `_audit*`, `_xray_scan`

## 1. Where things live

| Area | Files | Lines | Test files importing it |
| --- | --- | --- | --- |
| `tests` | 294 | 45,861 | 11 |
| `dfs_headless_cli` | 54 | 18,876 | 52 |
| `dfs-tui` | 93 | 18,799 | 0 |
| `dfs.modules.exploitation` | 45 | 12,278 | 34 |
| `kokertechdfs` | 46 | 10,819 | 60 |
| `dfs.core` | 46 | 8,501 | 114 |
| `scripts` | 19 | 4,626 | 0 |
| `dfs-core` | 18 | 4,389 | 0 |
| `dfs.modules.reporting` | 10 | 4,372 | 19 |
| `dfs.modules.forensics` | 18 | 3,171 | 17 |
| `dfs_headless_cli.exploit` | 9 | 3,125 | 6 |
| `dfs.modules.apk` | 17 | 3,094 | 16 |
| `dfs.modules.security` | 17 | 2,565 | 9 |
| `dfs.modules.crypto_wallet` | 3 | 2,513 | 5 |
| `dfs.modules.runtime` | 15 | 2,370 | 5 |
| `dfs.modules.extraction` | 15 | 2,214 | 19 |
| `dfs.modules.intelligence` | 8 | 1,225 | 7 |
| `dfs` | 12 | 1,169 | 7 |
| `dfs.modules.network` | 8 | 1,118 | 9 |
| `dfs.modules.credentials` | 11 | 1,111 | 15 |
| `dfs_headless_cli.actions` | 2 | 577 | 8 |
| `dfs.modules.ai` | 5 | 510 | 3 |

## 2. Area dependency graph

Python edges are drawn at 2+ importing files; section 4 has every edge.
An edge `A --> B` means a file in area A imports a module in area B. Rust edges are
drawn in full — they are few, and a dependency behind an API is still a dependency.

```mermaid
flowchart LR
  subgraph engine["Python engine (dfs/)"]
    n_dfs["dfs<br/>12 files · 1169 lines"]
    n_dfs_core["dfs.core<br/>46 files · 8501 lines"]
    n_dfs_modules_ai["dfs.modules.ai<br/>5 files · 510 lines"]
    n_dfs_modules_apk["dfs.modules.apk<br/>17 files · 3094 lines"]
    n_dfs_modules_credentials["dfs.modules.credentials<br/>11 files · 1111 lines"]
    n_dfs_modules_crypto_wallet["dfs.modules.crypto_wallet<br/>3 files · 2513 lines"]
    n_dfs_modules_exploitation["dfs.modules.exploitation<br/>45 files · 12278 lines"]
    n_dfs_modules_extraction["dfs.modules.extraction<br/>15 files · 2214 lines"]
    n_dfs_modules_forensics["dfs.modules.forensics<br/>18 files · 3171 lines"]
    n_dfs_modules_intelligence["dfs.modules.intelligence<br/>8 files · 1225 lines"]
    n_dfs_modules_network["dfs.modules.network<br/>8 files · 1118 lines"]
    n_dfs_modules_reporting["dfs.modules.reporting<br/>10 files · 4372 lines"]
    n_dfs_modules_runtime["dfs.modules.runtime<br/>15 files · 2370 lines"]
    n_dfs_modules_security["dfs.modules.security<br/>17 files · 2565 lines"]
  end
  subgraph cli["Headless CLI (dfs_headless_cli/)"]
    n_dfs_headless_cli["dfs_headless_cli<br/>54 files · 18876 lines"]
    n_dfs_headless_cli_actions["dfs_headless_cli.actions<br/>2 files · 577 lines"]
    n_dfs_headless_cli_exploit["dfs_headless_cli.exploit<br/>9 files · 3125 lines"]
  end
  subgraph gui["Desktop GUI (kokertechdfs/)"]
    n_kokertechdfs["kokertechdfs<br/>46 files · 10819 lines"]
  end
  subgraph native["Native + TUI (Rust)"]
    n_rust_dfs_core["dfs-core<br/>18 files · 4389 lines"]
    n_rust_dfs_tui["dfs-tui<br/>93 files · 18799 lines"]
  end
  subgraph harness["Tests and scripts"]
    n_scripts["scripts<br/>19 files · 4626 lines"]
    n_tests["tests<br/>294 files · 45861 lines"]
  end
  n_dfs -->|"6 files"| n_dfs_core
  n_dfs -->|"2 files"| n_dfs_modules_ai
  n_dfs -->|"6 files"| n_dfs_modules_intelligence
  n_dfs -->|"2 files"| n_dfs_modules_network
  n_rust_dfs_core -->|"1 file"| n_rust_dfs_tui
  n_dfs_core -->|"2 files"| n_dfs
  n_dfs_core -->|"3 files"| n_rust_dfs_core
  n_dfs_core -->|"2 files"| n_dfs_modules_reporting
  n_dfs_modules_apk -->|"12 files"| n_dfs_core
  n_dfs_modules_apk -->|"2 files"| n_dfs_modules_security
  n_dfs_modules_credentials -->|"3 files"| n_rust_dfs_core
  n_dfs_modules_credentials -->|"31 files"| n_dfs_core
  n_dfs_modules_crypto_wallet -->|"3 files"| n_dfs_core
  n_dfs_modules_exploitation -->|"42 files"| n_dfs_core
  n_dfs_modules_extraction -->|"46 files"| n_dfs_core
  n_dfs_modules_forensics -->|"9 files"| n_dfs_core
  n_dfs_modules_intelligence -->|"11 files"| n_dfs_core
  n_dfs_modules_network -->|"8 files"| n_dfs_core
  n_dfs_modules_reporting -->|"11 files"| n_dfs_core
  n_dfs_modules_runtime -->|"11 files"| n_dfs_core
  n_dfs_modules_security -->|"17 files"| n_dfs_core
  n_dfs_modules_security -->|"3 files"| n_dfs_modules_apk
  n_dfs_headless_cli -->|"9 files"| n_dfs
  n_dfs_headless_cli -->|"108 files"| n_dfs_core
  n_dfs_headless_cli -->|"6 files"| n_dfs_modules_ai
  n_dfs_headless_cli -->|"11 files"| n_dfs_modules_apk
  n_dfs_headless_cli -->|"13 files"| n_dfs_modules_credentials
  n_dfs_headless_cli -->|"3 files"| n_dfs_modules_crypto_wallet
  n_dfs_headless_cli -->|"14 files"| n_dfs_modules_exploitation
  n_dfs_headless_cli -->|"23 files"| n_dfs_modules_extraction
  n_dfs_headless_cli -->|"24 files"| n_dfs_modules_forensics
  n_dfs_headless_cli -->|"13 files"| n_dfs_modules_intelligence
  n_dfs_headless_cli -->|"7 files"| n_dfs_modules_network
  n_dfs_headless_cli -->|"16 files"| n_dfs_modules_reporting
  n_dfs_headless_cli -->|"10 files"| n_dfs_modules_runtime
  n_dfs_headless_cli -->|"27 files"| n_dfs_modules_security
  n_dfs_headless_cli -->|"2 files"| n_dfs_headless_cli_actions
  n_dfs_headless_cli_actions -->|"2 files"| n_dfs_headless_cli
  n_dfs_headless_cli_exploit -->|"34 files"| n_dfs_core
  n_dfs_headless_cli_exploit -->|"37 files"| n_dfs_modules_exploitation
  n_kokertechdfs -->|"16 files"| n_dfs_core
  n_kokertechdfs -->|"2 files"| n_dfs_modules_exploitation
  n_kokertechdfs -->|"3 files"| n_dfs_modules_reporting
  n_kokertechdfs -->|"2 files"| n_dfs_headless_cli
  n_scripts -->|"7 files"| n_kokertechdfs
  n_tests -->|"12 files"| n_dfs
  n_tests -->|"201 files"| n_dfs_core
  n_tests -->|"4 files"| n_dfs_modules_ai
  n_tests -->|"23 files"| n_dfs_modules_apk
  n_tests -->|"29 files"| n_dfs_modules_credentials
  n_tests -->|"6 files"| n_dfs_modules_crypto_wallet
  n_tests -->|"65 files"| n_dfs_modules_exploitation
  n_tests -->|"32 files"| n_dfs_modules_extraction
  n_tests -->|"28 files"| n_dfs_modules_forensics
  n_tests -->|"10 files"| n_dfs_modules_intelligence
  n_tests -->|"14 files"| n_dfs_modules_network
  n_tests -->|"24 files"| n_dfs_modules_reporting
  n_tests -->|"13 files"| n_dfs_modules_runtime
  n_tests -->|"14 files"| n_dfs_modules_security
  n_tests -->|"67 files"| n_dfs_headless_cli
  n_tests -->|"9 files"| n_dfs_headless_cli_actions
  n_tests -->|"6 files"| n_dfs_headless_cli_exploit
  n_tests -->|"136 files"| n_kokertechdfs
```

## 3. Entry points

| Surface | Where it starts |
| --- | --- |
| `dfs` (console script) | `dfs_headless_cli.main:cli` |
| `python -m dfs` | `dfs/__main__.py` |
| `python -m kokertechdfs` | `kokertechdfs/__main__.py` |
| `dfs-core` — native extension `dfs.dfs_core` | `dfs-core/src/lib.rs` |
| `dfs-tui` — Rust library crate | `dfs-tui/src/lib.rs` |

## 4. Every area-to-area edge

| From | To | Files |
| --- | --- | --- |
| `tests` | `dfs.core` | 201 |
| `tests` | `kokertechdfs` | 136 |
| `dfs_headless_cli` | `dfs.core` | 108 |
| `tests` | `dfs_headless_cli` | 67 |
| `tests` | `dfs.modules.exploitation` | 65 |
| `dfs.modules.extraction` | `dfs.core` | 46 |
| `dfs.modules.exploitation` | `dfs.core` | 42 |
| `dfs_headless_cli.exploit` | `dfs.modules.exploitation` | 37 |
| `dfs_headless_cli.exploit` | `dfs.core` | 34 |
| `tests` | `dfs.modules.extraction` | 32 |
| `dfs.modules.credentials` | `dfs.core` | 31 |
| `tests` | `dfs.modules.credentials` | 29 |
| `tests` | `dfs.modules.forensics` | 28 |
| `dfs_headless_cli` | `dfs.modules.security` | 27 |
| `dfs_headless_cli` | `dfs.modules.forensics` | 24 |
| `tests` | `dfs.modules.reporting` | 24 |
| `dfs_headless_cli` | `dfs.modules.extraction` | 23 |
| `tests` | `dfs.modules.apk` | 23 |
| `dfs.modules.security` | `dfs.core` | 17 |
| `dfs_headless_cli` | `dfs.modules.reporting` | 16 |
| `kokertechdfs` | `dfs.core` | 16 |
| `dfs_headless_cli` | `dfs.modules.exploitation` | 14 |
| `tests` | `dfs.modules.network` | 14 |
| `tests` | `dfs.modules.security` | 14 |
| `dfs_headless_cli` | `dfs.modules.credentials` | 13 |
| `dfs_headless_cli` | `dfs.modules.intelligence` | 13 |
| `tests` | `dfs.modules.runtime` | 13 |
| `dfs.modules.apk` | `dfs.core` | 12 |
| `tests` | `dfs` | 12 |
| `dfs.modules.intelligence` | `dfs.core` | 11 |
| `dfs.modules.reporting` | `dfs.core` | 11 |
| `dfs.modules.runtime` | `dfs.core` | 11 |
| `dfs_headless_cli` | `dfs.modules.apk` | 11 |
| `dfs_headless_cli` | `dfs.modules.runtime` | 10 |
| `tests` | `dfs.modules.intelligence` | 10 |
| `dfs.modules.forensics` | `dfs.core` | 9 |
| `dfs_headless_cli` | `dfs` | 9 |
| `tests` | `dfs_headless_cli.actions` | 9 |
| `dfs.modules.network` | `dfs.core` | 8 |
| `dfs_headless_cli` | `dfs.modules.network` | 7 |
| `scripts` | `kokertechdfs` | 7 |
| `dfs` | `dfs.core` | 6 |
| `dfs` | `dfs.modules.intelligence` | 6 |
| `dfs_headless_cli` | `dfs.modules.ai` | 6 |
| `tests` | `dfs.modules.crypto_wallet` | 6 |
| `tests` | `dfs_headless_cli.exploit` | 6 |
| `tests` | `dfs.modules.ai` | 4 |
| `dfs.core` | `dfs-core` | 3 |
| `dfs.modules.credentials` | `dfs-core` | 3 |
| `dfs.modules.crypto_wallet` | `dfs.core` | 3 |
| `dfs.modules.security` | `dfs.modules.apk` | 3 |
| `dfs_headless_cli` | `dfs.modules.crypto_wallet` | 3 |
| `kokertechdfs` | `dfs.modules.reporting` | 3 |
| `dfs` | `dfs.modules.ai` | 2 |
| `dfs` | `dfs.modules.network` | 2 |
| `dfs.core` | `dfs` | 2 |
| `dfs.core` | `dfs.modules.reporting` | 2 |
| `dfs.modules.apk` | `dfs.modules.security` | 2 |
| `dfs_headless_cli` | `dfs_headless_cli.actions` | 2 |
| `dfs_headless_cli.actions` | `dfs_headless_cli` | 2 |

_19 further edges with a lower file count are omitted._

## 5. Fan-in: what everything reaches for

| Module | Importing files | Importing files (first 3) |
| --- | --- | --- |
| `dfs.core.logging` | 92 | `dfs.core._case_common`, `dfs.core._case_store`, `dfs.core.acquisition` (+89) |
| `dfs.core.case` | 78 | `dfs.modules._case_enrichment_helpers`, `dfs.modules._case_enrichment_orchestrator`, `dfs.modules.forensics._timeline_helpers` (+75) |
| `dfs.core.exceptions` | 76 | `dfs.core._adb_device_queries`, `dfs.core._case_artifacts`, `dfs.core._case_reporting` (+73) |
| `dfs.core.device` | 41 | `dfs.core.device_selection`, `dfs.core.device_targeting`, `dfs.modules.apk.device_pull` (+38) |
| `dfs.core.serialize` | 33 | `dfs.core._case_runtime`, `dfs.core._case_store`, `dfs.modules._case_enrichment_orchestrator` (+30) |
| `kokertechdfs.theme.tokens` | 26 | `kokertechdfs.matrix.rain`, `kokertechdfs.theme`, `kokertechdfs.theme.qss` (+23) |
| `dfs.core.output` | 25 | `dfs_headless_cli.ai`, `dfs_headless_cli.analyze`, `dfs_headless_cli.apk` (+22) |
| `dfs.core.cli_instrumentation` | 21 | `dfs_headless_cli.ai`, `dfs_headless_cli.analyze`, `dfs_headless_cli.apk` (+18) |
| `kokertechdfs.ui.main_window` | 21 | `kokertechdfs.launcher`, `scripts.record_quickstart_gif`, `tests.gui.test_advanced_mode` (+18) |
| `dfs.core.security` | 20 | `dfs.core.custody`, `dfs.core.http`, `dfs.modules.credentials.fido2` (+17) |
| `dfs.modules.exploitation.results` | 19 | `dfs.modules.exploitation`, `dfs.modules.exploitation.adb_tcp.connector`, `dfs.modules.exploitation.adb_tcp.extractor` (+16) |
| `dfs_headless_cli` | 19 | `tests.unit.test_action_registry`, `tests.unit.test_analyze_evidence_failures`, `tests.unit.test_artifact_registration_scope` (+16) |
| `dfs.core.acquisition` | 18 | `dfs.modules.apk.secrets`, `dfs.modules.apk.vulnerability`, `dfs.modules.credentials._keystore_inventory` (+15) |
| `dfs.core` | 17 | `tests.unit.test_apk_device_pull`, `tests.unit.test_artifact_registration_scope`, `tests.unit.test_case_event_chain` (+14) |
| `dfs.modules.exploitation.authorization` | 17 | `dfs.modules.exploitation`, `dfs.modules.exploitation.action_policy`, `dfs.modules.exploitation.base` (+14) |
| `kokertechdfs.exports` | 17 | `kokertechdfs.ui.export_dialog`, `kokertechdfs.ui.export_orchestrator`, `kokertechdfs.ui.main_window` (+14) |
| `dfs.core._case_common` | 14 | `dfs.core._case_artifacts`, `dfs.core._case_jobs`, `dfs.core._case_reporting` (+11) |
| `dfs.core._case_store` | 14 | `dfs.core._case_artifacts`, `dfs.core._case_common`, `dfs.core._case_jobs` (+11) |
| `dfs.core.config` | 14 | `dfs.core.health`, `dfs.core.logging`, `dfs_headless_cli._tui_callback_helpers` (+11) |
| `kokertechdfs.ui.case_context_dialog` | 14 | `kokertechdfs.case_flow`, `kokertechdfs.case_persistence`, `kokertechdfs.launcher` (+11) |

## 6. Import cycles

No import cycle: every strongly connected component is a single module.

## 7. Rust crates

| Crate | Files | Lines | Most-reached modules (`use crate::…`) |
| --- | --- | --- | --- |
| `dfs-core` | 18 | 4,389 | — |
| `dfs-tui` | 93 | 18,799 | `app` (23), `ui` (9), `bridge` (4) |

Declared crate dependencies (Cargo path deps):

- `dfs-core` depends on `dfs-tui`

Cross-crate usage (files naming the other crate's modules):

- `dfs-core` -> `dfs-tui`: 1 file uses `dfs_tui::`

---

Regenerate with `./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py`;
`--check` exits non-zero when this file is stale.
