# KokertechDFS Operator & User Manual
**Document Version:** 1.4.1  
**Target Systems:** Android 7.0 through Android 15+  
**Host Workstations:** Linux (x86_64/arm64), Windows 10/11 (PowerShell/CMD), macOS (Apple Silicon/Intel)  
**Classification:** Forensics, Security Research & Auditing Standard Operating Procedures (SOP)

---

## Table of Contents

1. [Executive Summary & System Architecture](#1-executive-summary--system-architecture)
   - [1.1 Product Architecture](#11-product-architecture)
   - [1.2 Forensic Integrity & Chain of Custody Principles](#12-forensic-integrity--chain-of-custody-principles)
   - [1.3 Operational Roles](#13-operational-roles)
2. [Workstation & Lab Setup](#2-workstation--lab-setup)
   - [2.1 Hardware Requirements & Lab Prerequisites](#21-hardware-requirements--lab-prerequisites)
   - [2.2 Android Device Preparation & Forensic Hygiene](#22-android-device-preparation--forensic-hygiene)
   - [2.3 Software Installation & Environment Bootstrap](#23-software-installation--environment-bootstrap)
   - [2.4 Environment Diagnostics: Health & Doctor](#24-environment-diagnostics-health--doctor)
   - [2.5 Configuration Management (`dfs.toml`)](#25-configuration-management-dfstoml)
3. [Operator Interfaces](#3-operator-interfaces)
   - [3.1 Desktop Graphical Workstation (`kokertechdfs`)](#31-desktop-graphical-workstation-kokertechdfs)
   - [3.2 Terminal User Interface (`dfs` / `dfs tui`)](#32-terminal-user-interface-dfs--dfs-tui)
   - [3.3 Scriptable Headless CLI (`dfs --cli`)](#33-scriptable-headless-cli-dfs---cli)
   - [3.4 Classic Interactive Console (`dfs interactive`)](#34-classic-interactive-console-dfs-interactive)
   - [3.5 PowerShell 5.1 / 7+ Automation Module (`Dfs.psm1`)](#35-powershell-51--7-automation-module-dfspsm1)
4. [Core Operational Modules & Command Reference](#4-core-operational-modules--command-reference)
   - [4.1 Case Workspace & Evidence Custody (`dfs case`)](#41-case-workspace--evidence-custody-dfs-case)
   - [4.2 Device Management & ADB Transport (`dfs device`)](#42-device-management--adb-transport-dfs-device)
   - [4.3 Evidence Acquisition & Extraction (`dfs extract`)](#43-evidence-acquisition--extraction-dfs-extract)
   - [4.4 Forensic Analysis & Timeline Reconstruction (`dfs forensics`)](#44-forensic-analysis--timeline-reconstruction-dfs-forensics)
   - [4.5 Credential Recovery & Cryptanalysis (`dfs crack`)](#45-credential-recovery--cryptanalysis-dfs-crack)
   - [4.6 APK Reverse Engineering & Static Analysis (`dfs apk`)](#46-apk-reverse-engineering--static-analysis-dfs-apk)
   - [4.7 Dynamic Runtime Instrumentation (`dfs runtime`)](#47-dynamic-runtime-instrumentation-dfs-runtime)
   - [4.8 Device Posture & Attack Surface Audit (`dfs security`)](#48-device-posture--attack-surface-audit-dfs-security)
   - [4.9 Threat Intelligence & IOC Correlation (`dfs intel`)](#49-threat-intelligence--ioc-correlation-dfs-intel)
   - [4.10 Network Protocol Capture & Traffic Analysis (`dfs network`)](#410-network-protocol-capture--traffic-analysis-dfs-network)
   - [4.11 Cryptocurrency Wallet Forensics (`dfs crypto_wallet`)](#411-cryptocurrency-wallet-forensics-dfs-crypto_wallet)
   - [4.12 Authorized Exploitation & Wireless Research (`dfs exploit`)](#412-authorized-exploitation--wireless-research-dfs-exploit)
   - [4.13 Multi-Format Reporting & Case Verification (`dfs report`)](#413-multi-format-reporting--case-verification-dfs-report)
   - [4.14 Machine Learning & Anomaly Detection (`dfs ai`)](#414-machine-learning--anomaly-detection-dfs-ai)
5. [End-to-End Operational Playbooks](#5-end-to-end-operational-playbooks)
   - [5.1 Playbook A: Seized Physical Device Forensic Ingestion](#51-playbook-a-seized-physical-device-forensic-ingestion)
   - [5.2 Playbook B: Mobile Application Security & Penetration Testing](#52-playbook-b-mobile-application-security--penetration-testing)
   - [5.3 Playbook C: Incident Response & Mobile Malware Triage](#53-playbook-c-incident-response--mobile-malware-triage)
   - [5.4 Playbook D: Locked Device Credential Recovery](#54-playbook-d-locked-device-credential-recovery)
6. [Troubleshooting & Diagnostic Guide](#6-troubleshooting--diagnostic-guide)
7. [Appendix: Command Quick Reference Sheet](#7-appendix-command-quick-reference-sheet)

---

## 1. Executive Summary & System Architecture

### 1.1 Product Architecture

**KokertechDFS** is an integrated workstation designed for digital forensic analysts, mobile security assessors, incident responders, and penetration testers. The system couples a Python 3.12+ orchestration core with a compiled Rust (Edition 2021) native engine via PyO3 bindings.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        Operator Surfaces (UI)                          │
│  ┌────────────────┐  ┌────────────────┐  ┌───────────────┐  ┌────────┐ │
│  │  Desktop GUI   │  │  Terminal TUI  │  │ Headless CLI  │  │  PWSH  │ │
│  │ (PySide6 / Qt) │  │ (Ratatui/Rust) │  │ (Click/Rich)  │  │ Module │ │
│  └───────┬────────┘  └───────┬────────┘  └───────┬───────┘  └───┬────┘ │
└──────────┼───────────────────┼───────────────────┼──────────────┼──────┘
           │                   │                   │              │
           ▼                   ▼                   ▼              ▼
┌────────────────────────────────────────────────────────────────────────┐
│            Unified Action Catalog & Dispatch Contract                 │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
           ┌───────────────────────┴────────────────────────┐
           ▼                                                ▼
┌────────────────────────────────────┐   ┌───────────────────────────────┐
│     Python Engine (dfs)            │   │      Rust Native Core         │
│                                    │   │     (dfs-core / PyO3)         │
├────────────────────────────────────┤   ├───────────────────────────────┤
│ • Case Storage & Lineage Tracking  │   │ • Rayon Multi-Core Cracker    │
│ • ADB Socket Client & Transport    │   │ • Ring Cryptographic Primitives│
│ • Forensic Decoders & Parsers      │   │ • YARA-X Memory/File Scanner  │
│ • Frida Dynamic Hooking Manager    │   │ • Goblin ELF/DEX Header Parser│
│ • Static APK Decompilation Driver  │◄─►│ • Aho-Corasick Search Engine  │
│ • External Intel (VT, OTX, STIX)   │   │ • High-Speed SQLite Extractor │
│ • Report Renderers (HTML, PDF)     │   │ • 802.11 / BT Frame Crafter   │
│ • Scikit-Learn Anomaly & ML Models │   │ • WPS Pixie Dust & PBKDF2 Crk │
└────────────────────────────────────┘   └───────────────────────────────┘
```

The system is partitioned into two distinct package names:
1. **`dfs`**: The underlying engine, library, Rust bindings (`dfs.dfs_core`), and command-line execution interfaces (`dfs`, `dfs --cli`, `dfs interactive`).
2. **`kokertechdfs`**: The desktop Qt/PySide6 graphical user interface application.

### 1.2 Forensic Integrity & Chain of Custody Principles

To maintain legal admissibility under Federal Rules of Evidence (FRE Rule 902(14)) and international standards (ISO/IEC 27037):
- **Cryptographic Hashing**: Every extracted raw artifact and derived analytical report is immediately sealed with an initial SHA-256 hash.
- **Manifest Tracking**: The case file `manifest.json` acts as an append-only ledger tracking creation timestamps, operator identities, parent artifact references, and originating commands.
- **Integrity Auditing**: Operators can verify evidence at any stage using `dfs report integrity --case-dir <PATH>`, which traverses the workspace, recalculates hashes, and reports any tampering or sector bit-rot.
- **HMAC Digital Signatures**: Generated reports and evidence bundles can be digitally signed using secret keys (`--sign-key`) to guarantee investigator origin.

### 1.3 Operational Roles

- **Digital Forensics Examiner**: Primarily utilizes `dfs case`, `dfs extract`, `dfs forensics`, and `dfs report` to perform non-destructive, repeatable artifact acquisition, timeline correlation, and reporting.
- **Mobile Security Auditor / App Sec**: Focuses on `dfs apk`, `dfs runtime`, `dfs network`, and `dfs security` to audit Android packages against OWASP MASTG (Mobile Application Security Testing Guide) baselines.
- **Red Team / Wireless Researcher**: Operates under explicit written scope using `dfs exploit` and `dfs crack` for authorized penetration testing, rogue AP evaluations, and wireless credential assessments.

---

## 2. Workstation & Lab Setup

### 2.1 Hardware Requirements & Lab Prerequisites

#### Host Hardware
- **Processor**: x86_64 (Intel Core i5/i7/i9, AMD Ryzen 5/7/9) or ARM64 (Apple Silicon M-series). Multi-core architecture is strongly recommended for parallel cracking and YARA scanning.
- **Memory**: Minimum 8 GB RAM; 16 GB+ recommended for large SQLite carving and memory analysis.
- **Storage**: Fast NVMe SSD with at least 20 GB free disk space for raw device snapshot extraction.

#### Android Forensic Lab Gear
- **Faraday Bag / Shielded Enclosure**: Prevents remote wipe commands or wireless data modification upon device seizure.
- **Hardware Write-Blockers / MicroUSB / Type-C Data Blockers**: Used when physical charging is needed without risk of host-device data exchange.
- **High-Grade USB Hub**: Powered USB 3.2 Gen 2 hub supporting sustained data transfer across multiple concurrent ADB devices.

### 2.2 Android Device Preparation & Forensic Hygiene

> [!IMPORTANT]
> Always verify operational authority prior to connecting target devices.

1. **Isolation Mode**: Immediately place the device into Airplane Mode via quick settings or hardware physical switches. Disable Wi-Fi, Bluetooth, NFC, and Ultra-Wideband (UWB).
2. **Developer Options Enablement**:
   - Navigate to **Settings** > **About Phone**.
   - Tap **Build Number** seven (7) times until *"You are now a developer!"* appears.
   - Return to **Settings** > **System** > **Developer Options**.
   - Enable **USB Debugging**.
   - Enable **Stay Awake** (keeps screen on while plugged in, preventing lock screen timeouts).
   - If available, disable **Verify apps over USB** during testing to avoid host-side ADB verification timeouts.
3. **Host Key Authorization**:
   - Connect the device to the host workstation.
   - When the prompt *"Allow USB debugging?"* appears on the phone screen, check **Always allow from this computer** and tap **Allow**.

### 2.3 Software Installation & Environment Bootstrap

#### Method 1: Using `uv` (Recommended)

```bash
# Clone the repository
git clone https://github.com/StallionNz/KokertechDFS.git
cd KokertechDFS

# Create Python 3.12+ virtual environment
uv venv
# On Linux/macOS:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate

# Install build orchestrator and compile Rust native extension
uv pip install maturin
maturin develop --release

# Install all feature bundles
uv pip install -e ".[full]"
```

#### Method 2: Standard Pip & Maturin

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install --upgrade pip maturin
maturin develop --release
pip install -e ".[full]"
```

### 2.4 Environment Diagnostics: Health & Doctor

Before starting case work, verify that your local environment is fully operational.

#### Quick Core Health Check
```bash
dfs --cli health
```
Outputs high-level operational status:
```text
Overall: OK

Checks:
- adb: OK (path=C:\platform-tools\adb.exe)
- dfs_core: OK (native extension loaded)
- python: OK (3.12.4)
```

#### In-Depth Dependency Doctor
```bash
dfs --cli doctor
```
Audits optional third-party integrations, binary paths, and Python extras (`apk`, `frida`, `ml`, `threat-intel`, `network`, `pdf`).

#### Feature Capability Matrix
```bash
dfs --cli features --format table
```
Displays all engine capabilities, their maturity status (`production-ready`, `functional`, `best-effort`, `dependency-gated`), required extras, and known limitations.

### 2.5 Configuration Management (`dfs.toml`)

KokertechDFS loads its configuration using a strict hierarchy:
1. `DFS_CONFIG` environment variable.
2. `./dfs.toml` in the current working directory.
3. `~/.config/dfs/dfs.toml` (or `~/.dfs.toml`).
4. `/etc/dfs.toml` (system-wide).

#### Production `dfs.toml` Template:
```toml
# Logging verbosity: DEBUG, INFO, WARNING, ERROR
log_level = "INFO"

# Formatting: console (colored rich output) or json (structured ingestion)
log_format = "console"

# Custom ADB executable path (leave unset to search system PATH)
adb_path = "adb"

# Concurrency throttling to protect ADB daemon stability
rate_limit_per_device = 10
rate_limit_global = 50

# Optional persistent default case workspace
# active_case_id = "CASE-2026-001"
# active_case_dir = "/cases/CASE-2026-001"
```

---

## 3. Operator Interfaces

KokertechDFS provides five interchangeable operational surfaces. All five access the exact same underlying logic through the contract-driven Action Registry.

### 3.1 Desktop Graphical Workstation (`kokertechdfs`)

Launch the visual application:
```bash
kokertechdfs
```

```
┌────────────────────────────────────────────────────────────────────────┐
│ [ KOKERTECHDFS v1.4.1 ] ── Devices: 1 Connected ── Case: CASE-2026-001 │
├─────────────────────────┬──────────────────────────────────────────────┤
│ CONNECTED DEVICES       │ INVESTIGATION MODULES                        │
│ ┌─────────────────────┐ │ ┌────────────┐ ┌────────────┐ ┌────────────┐ │
│ │ Pixel 8 Pro (USB)   │ │ │ Credentials│ │ Extraction │ │ Forensics  │ │
│ │ Serial: 3A141JEHN   │ │ └────────────┘ └────────────┘ └────────────┘ │
│ │ Battery: 88%        │ │ ┌────────────┐ ┌────────────┐ ┌────────────┐ │
│ │ SELinux: Enforcing  │ │ │    APK     │ │  Runtime   │ │  Security  │ │
│ │ Root: No (SELinux)  │ │ └────────────┘ └────────────┘ └────────────┘ │
│ └─────────────────────┘ │ ┌────────────┐ ┌────────────┐ ┌────────────┐ │
│                         │ │ Intelligence│ │  Network   │ │   Report   │ │
│                         │ └────────────┘ └────────────┘ └────────────┘ │
├─────────────────────────┴──────────────────────────────────────────────┤
│ RESULT VIEWER / LOG STREAM                                             │
│ [INFO] [10:14:02] Case manifest loaded: /cases/CASE-001                │
│ [INFO] [10:14:05] Extracted 1,482 SMS messages (evidence/sms.json)     │
└────────────────────────────────────────────────────────────────────────┘
```

#### GUI Features
1. **Device Panel**: Automatically scans ADB every 2 seconds. Displays battery level, connection state, device properties, and privilege levels.
2. **Interactive Triage Wizard**: Prompts operators through selecting an active target, assigning an investigator identity, creating a case directory, and executing baseline extractions.
3. **Module Cards**: 15 categorized module cards. Clicking any card opens a dedicated parameter dialog with type validation (paths, integers, hashes).
4. **Result Viewer**: Real-time rendering of structured outputs, tabular records, JSON viewers, and error tracebacks.
5. **Theme Engine**: Fully styled with Matrix-inspired tokens (`#00FF41` neon green accent, JetBrains Mono font, dark backgrounds).

### 3.2 Terminal User Interface (`dfs` / `dfs tui`)

When operating in remote SSH sessions or headless environments:
```bash
dfs
# or explicitly
dfs tui
```

#### Navigation Controls
- `Up` / `Down` or `k` / `j`: Move selection between modules or actions.
- `Tab` / `Shift+Tab`: Cycle active focus across UI panels (Modules, Actions, Output Viewer).
- `Enter`: Select item, open action parameter dialog, or trigger execution.
- `/`: Filter and live-search across the action catalog.
- `Esc` or `q`: Dismiss dialogs, close result viewer, or exit.
- `Ctrl+C`: Gracefully stops the active job and invokes automatic terminal screen restoration (`stty sane`).

### 3.3 Scriptable Headless CLI (`dfs --cli`)

Used for unattended batch processing, automated pipelines, and CI/CD testing:
```bash
# Output format options: table (human-friendly) or json (machine parsing)
dfs --cli <MODULE> <COMMAND> [OPTIONS]
```

### 3.4 Classic Interactive Console (`dfs interactive`)

For operators who prefer a text-based numbered menu:
```bash
dfs interactive
```
Follow the numbered prompts to select devices, choose tasks, input values, and inspect outputs.

### 3.5 PowerShell 5.1 / 7+ Automation Module (`Dfs.psm1`)

Provides native cmdlets and dynamic tab completion for Windows PowerShell and cross-platform PowerShell 7 (`pwsh`).

#### Installation
```powershell
# From the repository root:
.\scripts\Install-DfsModule.ps1

# Or import manually into current session:
Import-Module .\scripts\Dfs.psm1
```

#### Cmdlet Reference Table

| Cmdlet | Equivalent CLI Workflow | Primary Function |
|---|---|---|
| `Get-DfsDevice` | `dfs device list` | Returns connected ADB devices as native PowerShell objects. |
| `New-DfsCase` | `dfs case init` | Initializes a forensic case folder structure and `manifest.json`. |
| `Get-DfsCase` | `dfs case manifest` | Reads and returns metadata from an existing case directory. |
| `Start-DfsExtraction` | `dfs extract ...` | Extracts SMS, contacts, browser, media, or call logs with serial auto-completion. |
| `Start-DfsSnapshot` | `dfs forensics snapshot` | Creates a full or partial device forensic snapshot archive. |
| `Get-DfsTimeline` | `dfs forensics timeline` | Compiles extracted records into a unified chronological event stream. |
| `New-DfsReport` | `dfs report generate` | Renders HTML, PDF, or JSON reports for the case workspace. |

---

## 4. Core Operational Modules & Command Reference

### 4.1 Case Workspace & Evidence Custody (`dfs case`)

All forensic extractions must be anchored to a managed case workspace. Workspaces maintain an immutable audit trail and prevent evidence cross-contamination.

```
/cases/CASE-2026-001/
├── manifest.json       <-- Signed artifact manifest & metadata ledger
├── evidence/           <-- Raw, unmodified extracted artifacts
│   ├── sms_dump.json
│   └── device_snapshot.tar
├── derived/            <-- Analyzed, carved, or correlated findings
│   ├── timeline.json
│   └── sqlite_carved.json
└── reports/            <-- Rendered HTML/PDF reports & signed digests
    ├── technical_report.html
    └── chain_of_custody.pdf
```

#### 1. Initialize a New Case
```bash
dfs --cli case init \
  --case-id "CASE-2026-001" \
  --examiner "Det. J. Miller" \
  --title "Corporate Espionage Triage" \
  --notes "Device seized from suspect vehicle. Preserved in Faraday bag." \
  --target-serial "3A141JEHN" \
  --output "/cases/CASE-2026-001"
```

#### 2. Inspect Case Manifest
```bash
dfs --cli case manifest --case-dir "/cases/CASE-2026-001" --format json
```

#### 3. Search Case Artifacts
```bash
dfs --cli case artifacts \
  --case-dir "/cases/CASE-2026-001" \
  --category "extraction-sms"
```

#### 4. Trace Artifact Lineage & Graph
```bash
# View parent-child derivation lineage
dfs --cli case lineage \
  --case-dir "/cases/CASE-2026-001" \
  --artifact-id "art_8f92b1"

# Print full ASCII lineage tree of the case
dfs --cli case graph --case-dir "/cases/CASE-2026-001"
```

#### 5. Export Case Bundle
Creates a sealed ZIP archive of the entire case workspace with manifest checksums:
```bash
dfs --cli case export \
  --case-dir "/cases/CASE-2026-001" \
  --output "/exports/CASE-2026-001-sealed.zip"
```

---

### 4.2 Device Management & ADB Transport (`dfs device`)

Provides low-level discovery, connection, and property interrogation for physical devices and emulators.

#### 1. List Attached Devices
```bash
dfs --cli device list --format table
```
*Output Columns:* `Serial`, `ADB State`, `Engine State`, `Model`, `Device`, `Transport ID`.

#### 2. Connect Remote ADB Device (Wi-Fi / Ethernet)
```bash
dfs --cli device connect "192.168.1.145:5555"
```

#### 3. Inspect Comprehensive Device Properties
```bash
dfs --cli device info -s "3A141JEHN" --format table
```
Queries `ro.build.version.release`, `ro.product.model`, `ro.crypto.state`, security patch dates, CPU ABI architecture, and hardware Keystore support.

---

### 4.3 Evidence Acquisition & Extraction (`dfs extract`)

Extracts application and operating system data using standard Android Content Providers, filesystem pulls, and SQLite queries.

#### 1. SMS & MMS Extraction
Extracts all message text, sender/recipient telephone numbers, timestamps, read status, and message thread IDs:
```bash
dfs --cli extract sms -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 2. Contact Book Extraction
Extracts contact names, phone numbers, email addresses, organizations, and last updated timestamps:
```bash
dfs --cli extract contacts -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 3. Call History Logs
Extracts call records including duration, caller name, number, direction (incoming, outgoing, missed), and epoch timestamp:
```bash
dfs --cli extract call-logs -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 4. Web Browser Artifacts (Chrome & Firefox)
Pulls history databases, bookmarks, saved logins, cookies, and active download queues:
```bash
# Chrome Extraction
dfs --cli extract browser -s "3A141JEHN" --browser chrome --case-dir "/cases/CASE-2026-001"

# Firefox Extraction
dfs --cli extract browser -s "3A141JEHN" --browser firefox --case-dir "/cases/CASE-2026-001"
```

#### 5. Encrypted Messaging Artifacts
Extracts application database stores, media caches, and keys where access permissions permit:
```bash
# WhatsApp
dfs --cli extract messaging -s "3A141JEHN" --app whatsapp --case-dir "/cases/CASE-2026-001"

# Signal
dfs --cli extract messaging -s "3A141JEHN" --app signal --case-dir "/cases/CASE-2026-001"

# Telegram
dfs --cli extract messaging -s "3A141JEHN" --app telegram --case-dir "/cases/CASE-2026-001"
```

#### 6. Location Caches & Geo-Artifacts
Pulls GPS cache databases, Wi-Fi location history, and cell tower triangulation points:
```bash
dfs --cli extract location -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 7. Media & EXIF Metadata Analysis
Extracts photos, videos, and audio files while automatically parsing embedded EXIF tags (camera model, GPS coordinates, capture date):
```bash
dfs --cli extract media -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 8. Full Extraction Suite Sweep
Sequentially executes all extraction modules and records every artifact in the case manifest:
```bash
dfs --cli extract all -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

---

### 4.4 Forensic Analysis & Timeline Reconstruction (`dfs forensics`)

Transforms raw acquired evidence into correlated timelines, carved SQLite databases, and structured analytical findings.

#### 1. Forensic Snapshot
Creates a raw TAR archive of specified partitions or directories, with optional AES-256-GCM encryption:
```bash
dfs --cli forensics snapshot \
  -s "3A141JEHN" \
  --full \
  --encrypt \
  --case-dir "/cases/CASE-2026-001"
```
*Note: Generates `snapshot_<serial>.tar.meta.json` and `snapshot_<serial>.tar.key` containing cryptographic metadata and decryption keys.*

#### 2. SQLite Inspection
Analyzes internal database structure, page usage, schema tables, row counts, and unallocated page space:
```bash
dfs --cli forensics sqlite "/cases/CASE-2026-001/evidence/mmssms.db" \
  --case-dir "/cases/CASE-2026-001"
```
*The default reads the schema, a sample row per table and the row counts `ANALYZE` recorded (`sqlite_stat1`); it does not read the whole file, so the output says `Integrity check: not run (pass --deep)`. Add `--deep` to scan every table for exact counts and run `PRAGMA integrity_check` — minutes on a multi-gigabyte database.*

*`pragma.journal_mode` is the mode of the private read-only copy the analysis opens, and `journal_mode_source: "connection"` says so. The file's own answer is beside it: `header_journal_mode` (`wal` or `rollback`) with `write_version` and `read_version`, read from header bytes 18 and 19. A WAL database that was closed cleanly has no `-wal` left and still reports `wal` there, where the copy answers `delete` — and when the two disagree the command prints `Journal mode: header says wal (write 2, read 2); opened copy says delete`. `delete`, `truncate`, `persist` and `off` all record header version 1, so a closed file cannot say which of the four it was, and the payload reports `rollback` rather than inventing one.*

#### 3. Deleted Record Recovery (SQLite & WAL)
Carves deleted row records from database free pages and write-ahead logs (`.wal`):
```bash
dfs --cli forensics recover "/cases/CASE-2026-001/evidence/mmssms.db" \
  --case-dir "/cases/CASE-2026-001"
```
*The database, its `-journal` and its `-wal` are streamed in fixed-size segments, so memory stays flat however large the file is — a 256 MiB database peaks around 24 MiB, and the peak is the same at 64 MiB. `--max-fragments` caps the returned fragments (default 500), and a run that stops there says so rather than passing a sample off as a census: the summary carries `max_fragments` and `fragment_cap_reached`, the command prints `Fragment cap: stopped at --max-fragments N; fragments returned are a sample`, and the TUI's one-line result says the same. The cap and the byte budget are separate facts — `fragment_cap_reached` can be true while `truncated` is false. `--max-bytes <bytes>` stops the scan at that many bytes of each evidence file — the database and each sidecar — and it is a budget, not a limit, so the result records `truncated: true` with `scanned_bytes`, `size_bytes` and `budget_bytes` instead of failing, and the console says so. Those two totals cover every file the scan opened, not only the database: on a hard-stopped WAL database the `-wal` can hold every recovered value while the database itself is one page, so a main-file-only `scanned_bytes` understated what was read. When a `-wal` is present the command also prints the log's transactions in order — `WAL: 3 transactions (3 committed): frames 0-1, frames 2-114, frames 115-120` — grouped on each frame's commit marker, and the payload carries the same sequence in `wal_transactions` with frame, byte and page ranges; frames past the last commit are printed as never committed. That is an order, not a timeline: a WAL frame records no time, so no commit can be dated from the log itself. A `-wal` is read only after its own header says it is one — the magic (`0x377f0682` or `0x377f0683`), format version, page size and header checksum are validated, and every frame's checksum is verified against the running pair — so a stale WAL from another database or a torn write yields no transactions and a named reason instead of an invented count. The summary carries `wal_status` (`absent`, `ok`, `partial` or `failed`), `wal_error`, `wal_rejected_frames` and `wal_parse_stopped_at_frame`, the frames before a failure are kept, and the console prints `WAL: not fully read — …` where it used to print nothing. A database whose page-1 header is unreadable is no longer refused: it is recovered through its `-wal` and `-journal` with `header_unreadable: true` and the WAL's own page size, which is the case the sidecars exist for.*

#### 4. Unified Timeline Reconstruction
Correlates timestamps across SMS, call logs, browser sessions, chat messages, and location fixes into a unified chronological event ledger:
```bash
dfs --cli forensics timeline \
  --case-dir "/cases/CASE-2026-001" \
  --output "/cases/CASE-2026-001/derived/unified_timeline.json"
```
*`--max-events` caps the returned ledger at the **newest** events (default 5000), because recent activity is what a timeline is read for. A capped run is never passed off as the whole case: the payload carries `truncated`, `hidden_count`, `total_event_count` and the `max_events` in force — so the total is `event_count + hidden_count` — and both the command and the TUI say `Timeline truncated: showing the newest N of M events (K oldest omitted)`.*

*To page a long case instead of capping it, pass `--since` and/or `--until`. Both bounds are inclusive, accept epoch milliseconds or an ISO-8601 instant, and an ISO-8601 value with no offset is read as UTC — the command prints the resolved window so the assumption is visible:*
```bash
dfs --cli forensics timeline --case-dir "/cases/CASE-2026-001" \
  --since 2023-11-14T00:00:00Z --until 2023-11-15T00:00:00Z
```
*Events outside the window are counted in `out_of_window_count`, so the whole case stays recoverable as `event_count + hidden_count + out_of_window_count`, and an inverted window (`--since` later than `--until`) is refused with exit 2 instead of being written as an empty report that reads like no activity.*

*Records with no timestamp cannot be placed on the ledger. They are listed in `undated_items`, which is a sample of 40 (`undated_max_items`): `undated_item_count` is the true count, and `undated_truncated`/`undated_hidden_count` say the returned rows are a sample and how many were left out. Both the command and the TUI repeat it as `Undated items truncated: showing 40 of 60 items (20 omitted)`.*

#### 5. Artifact Directory Parser (ALEAPP Compatibility)
Ingests an evidence directory (or external ALEAPP export) and normalizes system accounts, app usage statistics, Bluetooth pairings, and notification history:
```bash
dfs --cli forensics artifacts \
  --dir "/cases/CASE-2026-001/evidence/raw_dump" \
  --case-dir "/cases/CASE-2026-001"
```

#### 6. Raw File Carving
Scans raw disk dumps or unallocated space binaries for known file headers (JPEG, PNG, SQLite, PDF, ZIP):
```bash
dfs --cli forensics carve "/evidence/userdata_raw.img" \
  --output "/cases/CASE-2026-001/derived/carved_files"
```
*`--max-matches` caps how many files are written (default 25). The image is streamed through an 8 MiB window — a 512 MiB image carves with a 16 MiB peak — so a multi-gigabyte image needs no extra RAM and works with the default budget of the whole file. `--max-bytes <bytes>` stops the scan there and records `truncated: true` with `scanned_bytes`, `size_bytes` and `budget_bytes`, which the console repeats.*

*A carved file appears in the output directory only once it is complete: each match is written beside it as `.<name>.part` and renamed into place, so a read that fails mid-copy discards it and stops the command with the artifact, the bytes expected and the bytes received instead of leaving a truncated file that reads as evidence. Matches already carved keep their files.*

---

### 4.5 Credential Recovery & Cryptanalysis (`dfs crack`)

Performs high-speed offline cracking via native Rust extensions, alongside device-side credential extraction.

#### 1. Numeric PIN Brute-Forcing (Rust Accelerated)
Uses Rayon multi-threading to brute-force 4 to 8-digit numeric PIN hashes:
```bash
dfs --cli crack pin \
  --hash "7b52009b64fd0a2a49e6d8a939753077792b0554" \
  --algo sha1 \
  --length 4
```
*Execution Speed: Approximately 10–50 million hashes per second depending on host CPU architecture.*

#### 2. Dictionary & Wordlist Attacks
Executes dictionary attacks against extracted SHA-1, SHA-256, or SHA-512 password hashes:
```bash
dfs --cli crack password \
  --hash "ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f" \
  --algo sha256 \
  --wordlist "/wordlists/rockyou.txt"
```

#### 3. Rule-Based Mutation Cracking
Applies rule mutations (capitalization, leet-speak substitutions, numerical suffixes):
```bash
dfs --cli crack password-rules \
  --hash "d033e22ae348aeb5660fc2140aec35850c4da997" \
  --algo sha1 \
  --wordlist "/wordlists/common_corporate.txt" \
  --max-suffix 999
```

#### 4. Android Gesture Lock Recovery (`gesture.key`)
Calculates the SHA-1 hash of 3×3 grid coordinate sequences (0–8) and renders the visual pattern:
```bash
dfs --cli crack gesture \
  --hash "e649ef2433ff4b55c2d3a39e7bf3d944c66c89be"
```
*Example Visual Output:*
```text
Recovered Pattern: [0, 1, 2, 5, 8]
Visual Grid:
  [X] ── [X] ── [X]
                 │
  [ ]    [ ]    [X]
                 │
  [ ]    [ ]    [X]
```

#### 5. Stored Wi-Fi Passwords Extraction
Pulls plaintext network SSIDs and PSKs from `/data/misc/wifi/wpa_supplicant.conf` or Android Apex modular stores:
```bash
dfs --cli crack wifi -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 6. Android Keystore Metadata & FIDO2 Passkeys
Enumerates Keystore aliases, hardware backing levels (TEE vs. StrongBox), and extracts web authentication Passkey descriptors:
```bash
dfs --cli crack keystore -s "3A141JEHN"
dfs --cli crack passkey -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

---

### 4.6 APK Reverse Engineering & Static Analysis (`dfs apk`)

Performs static analysis, manifest security auditing, secret token detection, and decompilation.

#### 1. Live Device APK Pull
Locates and downloads the base APK for any installed package directly from a connected device:
```bash
dfs --cli apk pull -s "3A141JEHN" \
  --package "com.target.banking" \
  --output "./apks/target_banking.apk"
```

#### 2. Automated Decompilation
Decompiles APK binaries into Smali, resource XMLs, and Java sources:
```bash
dfs --cli apk decompile "./apks/target_banking.apk" \
  --mode hybrid \
  --case-dir "/cases/CASE-2026-001"
```
*Modes:*
- `auto`: Automatically selects the best available engine.
- `unpack`: Pure Python ZIP extraction of raw DEX and resources.
- `apktool`: Decodes resources and disassembles DEX to Smali.
- `jadx`: Recovers readable Java sources.
- `hybrid`: Combines `apktool` resource decoding with `jadx` source recovery.

#### 3. AndroidManifest Security Audit
Evaluates exported components, debuggable flags, backup configurations, and intent filters:
```bash
dfs --cli apk manifest "./apks/target_banking.apk"
```

#### 4. Permission Risk Scoring
Audits requested Android permissions against a weighted severity risk index (identifies SMS interception, background location, and audio recording):
```bash
dfs --cli apk permissions "./apks/target_banking.apk"
```

#### 5. Hardcoded Secrets & Token Scanner
Scans Smali and resource files for API credentials, AWS tokens, Google Cloud keys, and hardcoded private keys:
```bash
dfs --cli apk secrets "./apks/target_banking.apk"
```

#### 6. YARA-X Signature Scanning
Scans compiled DEX files and native `.so` libraries using custom or bundled YARA rules:
```bash
dfs --cli apk scan "./apks/target_banking.apk" \
  --rules "./rules/malware_indicators.yar"
```

#### 7. Full Static Analysis Summary
Runs manifest inspection, secret scanning, permission scoring, and OWASP MASTG compliance checks in a single pass:
```bash
dfs --cli apk analyze "./apks/target_banking.apk" \
  --case-dir "/cases/CASE-2026-001"
```

#### 8. What the report shows of an APK analysis
Every registered analysis of a package (`apk analyze`, `apk vulnerability`,
`apk permissions`, `apk scan`, decompile) is merged into one card per package in
the report, keyed on the package name rather than on the artifact. The card list
stops at five packages, and a case holding more says where it stops, under the
APK heading:

```
showing 5 of 6 packages (1 beyond the display cap)
```

That sentence appears only when the case holds more packages than the page
renders; five or fewer prints nothing. The figures behind it —
`apk_summary.package_count`, `package_shown` and `package_hidden_count` in the
report context — count every merged package, not the rendered cards. The
technical report's **APK Analyses** table lists every package the case holds —
risk level and score, permission score, exported components, findings, YARA
matches and signing verdict — and its `Download CSV` writes them all, one row per
package, with each permission list joined by `; `. The CSV carries those summary
columns rather than the full manifest or finding text; when that detail has to be
in the deliverable, run the `dfs apk` commands above per package and attach their
documents, rather than relying on the consolidated page.

---

### 4.7 Dynamic Runtime Instrumentation (`dfs runtime`)

Uses Frida to perform dynamic process hooking, in-memory cryptanalysis, and method tracing on live applications.

> [!NOTE]
> Requires `frida-server` running on the target device matching the host `frida` package version.

#### 1. Apply Built-in Security Bypasses
Injects pre-built hooking scripts to disable client-side security controls:
```bash
# Bypass SSL Certificate Pinning (TrustManager, OkHttp3, Conscrypt)
dfs --cli runtime hook \
  -s "3A141JEHN" \
  --app "com.target.banking" \
  --script ssl_unpinning

# Bypass Root Detection (Checks for Su binaries, Build tags, Magisk)
dfs --cli runtime hook \
  -s "3A141JEHN" \
  --app "com.target.banking" \
  --script root_bypass
```

#### 2. Live Method Tracing
Monitors class and method invocations in real-time, logging arguments and return values:
```bash
dfs --cli runtime trace \
  -s "3A141JEHN" \
  --app "com.target.banking" \
  --class "javax.crypto.Cipher" \
  --method "doFinal"
```

#### 3. Process Memory Search
Searches live process memory space for specific strings or byte patterns:
```bash
dfs --cli runtime memory search \
  -s "3A141JEHN" \
  --app "com.target.banking" \
  --pattern "Bearer eyJ"
```

#### 4. Process Heap Dump
Dumps process heap contents to disk for offline analysis:
```bash
dfs --cli runtime memory dump \
  -s "3A141JEHN" \
  --app "com.target.banking" \
  --case-dir "/cases/CASE-2026-001"
```

---

### 4.8 Device Posture & Attack Surface Audit (`dfs security`)

Evaluates the physical and software hardening posture of the target device.

#### 1. Comprehensive Device Security Audit
```bash
dfs --cli security scan -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 2. SELinux & Bootloader Integrity Checks
```bash
# Verify SELinux policy state (Enforcing vs. Permissive)
dfs --cli security selinux -s "3A141JEHN"

# Query bootloader lock and verified boot (AVB) status
dfs --cli security bootloader -s "3A141JEHN"

# Interrogate Hardware Security Modules (Keymaster, TEE, StrongBox)
dfs --cli security hardware -s "3A141JEHN"
```

#### 3. Installed Application Vulnerability Sweep
Audits all third-party applications on the device, flagging high-risk attack surfaces:
```bash
dfs --cli security sweep -s "3A141JEHN" --case-dir "/cases/CASE-2026-001"
```

#### 4. Exported Attack Surface Probing
Enumerates exported Content Providers, Broadcast Receivers, and vulnerable Deep Link handlers:
```bash
dfs --cli security attack-surface -s "3A141JEHN" \
  --package "com.target.banking"
```

#### 5. OWASP MASTG Summary
Maps all observed security findings against the OWASP Mobile Application Security Testing Guide taxonomy:
```bash
dfs --cli security owasp --case-dir "/cases/CASE-2026-001"
```

---

### 4.9 Threat Intelligence & IOC Correlation (`dfs intel`)

Correlates extracted artifacts, package hashes, external network connections, and system versions against threat intelligence feeds.

#### 1. VirusTotal Reputation Queries
Requires `VT_API_KEY` environment variable:
```bash
# Query File Hash
dfs --cli intel virustotal file "9f83c6051414d0d80ba47e595230fa71"

# Query External IP Address
dfs --cli intel virustotal ip "198.51.100.45"

# Query Domain Name
dfs --cli intel virustotal domain "malicious-c2-node.com"
```

#### 2. AlienVault OTX Lookups
Requires `OTX_API_KEY` environment variable:
```bash
dfs --cli intel otx reputation "malicious-c2-node.com"
```

#### 3. Local IOC Database & STIX/TAXII Ingestion
Maintains an offline indicator database for air-gapped lab investigations:
```bash
# Sync from remote STIX/TAXII threat feed
dfs --cli intel ioc sync --feed "https://threat-intel.internal/taxii2/"

# Scan extracted case artifacts against local IOC database
dfs --cli intel ioc scan --case-dir "/cases/CASE-2026-001"
```

#### 4. Android Kernel & Patch CVE Correlation
Matches the device's kernel build and Android Security Patch Level (SPL) against known unpatched CVEs:
```bash
dfs --cli intel cve --kernel "5.10.149-android12-9-g839210" --spl "2023-04-05"
```

---

### 4.10 Network Protocol Capture & Traffic Analysis (`dfs network`)

Provides network packet capture and offline protocol analysis.

#### 1. Live On-Device Packet Capture
Orchestrates `tcpdump` over ADB on rooted target devices:
```bash
dfs --cli network capture \
  -s "3A141JEHN" \
  --duration 60 \
  --iface "wlan0" \
  --output "/cases/CASE-2026-001/evidence/live_capture.pcap"
```

#### 2. PCAP Traffic Dissection & Summary
Summarizes conversations, packet counts, protocol distributions, and top bandwidth consumers:
```bash
dfs --cli network summarize "/cases/CASE-2026-001/evidence/live_capture.pcap"
```

#### 3. API Endpoint Discovery
Reconstructs REST and RPC HTTP/HTTPS endpoints from packet capture files:
```bash
dfs --cli network api-discovery "/cases/CASE-2026-001/evidence/live_capture.pcap" \
  --case-dir "/cases/CASE-2026-001"
```

#### 4. What the report shows of a capture analysis

Each registered analysis (from `network summarize` or `network api-discovery`)
becomes a card in the report. The card list stops at five, so a case that holds
more says where it stops, under the traffic heading:

```
showing 5 of 20 analyses (15 beyond the display cap)
```

That sentence appears only when the page is short of the case; a case with five
analyses or fewer prints nothing. It describes the page, not the data: the
case-wide traffic figures in the report payload (`traffic_summary` — analysis
count, request and response totals, hosts, TLS server names, packets) are summed
over every analysis, and `report generate --format json` writes them beside the
five rendered cards. A capture that failed to parse is named in the report's
acquisition-completeness section however far down the list it sorts. For the whole
set, the technical report's **Network Traffic Analyses** table lists every
analysis and its `Download CSV` writes them all; the executive report's traffic CSV
downloads the same complete set, and each row carries `status` and `error` so a
failed parse is not exported as an empty capture.

---

### 4.11 Cryptocurrency Wallet Forensics (`dfs crypto_wallet`)

Discovers and inspects cryptocurrency wallet artifacts across application storage.

#### 1. Wallet Database Auto-Discovery
Scans app sandbox storage for known wallet databases (Bitcoin, Ethereum, Trust Wallet, MetaMask):
```bash
dfs --cli crypto_wallet wallet "/cases/CASE-2026-001/evidence/metamask.db" \
  --lookup \
  --case-dir "/cases/CASE-2026-001"
```

#### 2. BIP-39 Mnemonic Phrase Recovery
Scans unallocated space and memory dumps for 12 or 24-word recovery seed phrases, validating word order and checksums against the official BIP-39 wordlist:
```bash
dfs --cli crypto_wallet scan-phrases "/cases/CASE-2026-001/evidence/memory.dmp"
```

---

### 4.12 Authorized Exploitation & Wireless Research (`dfs exploit`)

> [!CAUTION]
> **RESTRICTED RESEARCH INTERFACE**
> 
> Exploitation modules are designed exclusively for authorized penetration tests, red-team assessments, and verified laboratory evaluations.
> All operations require an explicit authorization scope, support dry-run simulation, and write to an immutable audit trail.

#### 1. Check Authorization Scope & Status
```bash
dfs --cli exploit status
```
Displays active operator identity, scope expiration timers, lab-mode toggles, and recent action audit records.

#### 2. Wi-Fi Frame Crafting & Deauthentication
```bash
# Inject 802.11 deauthentication frames (Authorized lab testing only)
dfs --cli exploit wifi deauth \
  --bssid "00:11:22:33:44:55" \
  --client "AA:BB:CC:DD:EE:FF" \
  --count 10 \
  --operator "Lead Tester"
```

#### 3. WPS PIN Attacks (Pixie Dust Acceleration)
Uses the native Rust engine to test WPS PIN vulnerabilities:
```bash
dfs --cli exploit wifi wps-pixie \
  --bssid "00:11:22:33:44:55" \
  --dry-run
```

#### 4. WPA/WPA2 4-Way Handshake Cracking
Multi-threaded PBKDF2-SHA1 parallel dictionary attack against captured handshakes:
```bash
dfs --cli exploit wifi crack-handshake \
  --pcap "/evidence/wpa_handshake.pcap" \
  --ssid "Corporate-Guest" \
  --wordlist "/wordlists/rockyou.txt"
```

#### 5. Bluetooth Vulnerability Probing
Enumerates Bluetooth Low Energy (BLE) GATT attributes, RFCOMM channels, and tests pairing implementations:
```bash
dfs --cli exploit bluetooth scan --duration 30
```

#### 6. Zero-Click Vulnerability Research Chains
Validates zero-click vulnerability vectors (including CVE-2025-48593 research implementations):
```bash
dfs --cli exploit zeroclick test \
  --target "192.168.1.180" \
  --vector "cve-2025-48593" \
  --dry-run
```

#### 7. Automated Multi-Vector Exploitation
Attempts available vectors sequentially to acquire shell or root access under authorized scope:
```bash
dfs --cli exploit auto \
  --target "192.168.1.180" \
  --access-level "shell" \
  --case-dir "/cases/CASE-2026-001"
```

---

### 4.13 Multi-Format Reporting & Case Verification (`dfs report`)

Generates courtroom-admissible, multi-format forensic reports with cryptographic evidence seals.

#### 1. Generate Interactive HTML Report
```bash
dfs --cli report generate \
  --case-dir "/cases/CASE-2026-001" \
  --format html \
  --template technical \
  --output "/cases/CASE-2026-001/reports/technical_report.html"
```

#### 2. Generate Executive Summary PDF
```bash
dfs --cli report generate \
  --case-dir "/cases/CASE-2026-001" \
  --format pdf \
  --template executive \
  --output "/cases/CASE-2026-001/reports/executive_summary.pdf"
```

#### 3. Chain of Custody Certificate
Generates a formal chain-of-custody tracking receipt listing every evidence file, its ingest timestamp, file size, SHA-256 digest, and handling investigator:
```bash
dfs --cli report chain-of-custody \
  --case-dir "/cases/CASE-2026-001" \
  --format html \
  --output "/cases/CASE-2026-001/reports/chain_of_custody.html"
```

#### 4. Case Workspace Integrity Verification
Traverses the workspace, recalculates SHA-256 hashes for all registered files, compares them against `manifest.json`, and flags any discrepancies:
```bash
dfs --cli report integrity --case-dir "/cases/CASE-2026-001"
```

To gate a workflow on the verdict instead of reading a file, add `--check`. It
writes nothing and registers nothing, prints `case record: <verdict>` and exits:

```bash
dfs --cli report integrity --case-dir "/cases/CASE-2026-001" --check
```

| Exit | Meaning |
|---|---|
| `0` | The case record is verified. |
| `1` | The record is not verified and not tampered with — an empty inventory or an unknown verdict. |
| `2` | The record is invalid: an artifact was modified or unreadable, or the audit trail does not verify. |

On a non-zero exit the verdict goes to stderr, followed by `advisory: ...`
naming what to investigate. Nothing is written and no artifact is registered, so
the check can be run on a case that must not change.

#### 5. Digitally Sign Forensic Deliverables
Applies an HMAC-SHA256 digital signature to verify report authenticity:
```bash
dfs --cli report generate \
  --case-dir "/cases/CASE-2026-001" \
  --format html \
  --sign-key "LAB_SECRET_KEY_HEX_9821"
```

#### 6. FRE 902(14) Certification
Emits the certificate the rule asks for — the process of digital identification,
written down: the examiner, the tool and its version, the UTC window the evidence
was collected in, and one SHA-256 pair per artifact (the hash recorded at
registration, and the hash of the bytes re-read at export).

```bash
dfs --cli report certify --case-dir "/cases/CASE-2026-001"
```

The document is written as canonical JSON (sorted keys, compact separators,
UTF-8) and carries a `digest` over its own body, so a detached signature covers
exactly the bytes that are kept:

```bash
dfs --cli report certify \
  --case-dir "/cases/CASE-2026-001" \
  --sign --private-key "%USERPROFILE%\keys\examiner_private.pem"
```

`--sign` uses GPG when it is present (`--gpg-key-id` selects a key), and
`--private-key` signs with an RSA key instead. Either way the signature lands
beside the document and is registered in the case as `certification-signature`.
The suffix names the format: GPG's armoured signature is `.asc`, while the RSA
key's detached RSA-PSS signature is raw bytes and is written `.sig`. Both are
detached — signing never changes the signed bytes — and both verify with the
matching public key.

A warrant's window is a legal fact, not a property of the case store, so it can
be stated instead of derived with `--window-start` / `--window-end` (ISO-8601;
a value with no offset is read as UTC, and the payload records
`window.source: examiner`). The exit status is the case record's verdict, the
same vocabulary as `report integrity --check`: `0` verified, `1` not verified
(empty inventory, unknown verdict), `2` invalid. A certification over modified
or unreadable evidence says so in `artifacts[].status`, `verdict` and
`advisory`, and exits 2 — it does not fail to write, and it does not read as a
clean one.

#### 7. Where a long section stops

Two report sections render a fixed number of cards and say so, rather than
passing a sample off as the whole case: network traffic analyses stop at five,
and APK packages stop at five. A case that holds more prints one muted line
under the section heading; a case that fits prints nothing at all:

```
showing 5 of 20 analyses (15 beyond the display cap)
showing 5 of 6 packages (1 beyond the display cap)
```

The figures behind those lines describe the case, not the five cards: the
traffic rollup in the report payload sums every parsed analysis, `apk_summary`
counts every merged package, and a capture that failed to parse still reaches
the acquisition-completeness section. The whole sets are exportable — the technical
report lists and downloads every analysis and every package — so the cap
shortens the page, never the evidence. The two commands whose output those
sections render are documented in §4.10 (`dfs network`) and §4.6 (`dfs apk`).

---

### 4.14 Machine Learning & Anomaly Detection (`dfs ai`)

Uses lightweight machine learning models to accelerate artifact triage.

#### 1. Multivariate Log Anomaly Scoring
Identifies behavioral anomalies across extracted device logs and network traffic:
```bash
dfs --cli ai anomaly \
  --input "/cases/CASE-2026-001/derived/unified_timeline.json" \
  --feature "hour_of_day" \
  --feature "event_frequency" \
  --feature "data_volume" \
  --case-dir "/cases/CASE-2026-001"
```

#### 2. APK Threat Classifier
Uses scikit-learn models to classify APK files based on static permission vectors and decompiled API calls:
```bash
# Train classifier from a folder of known benign/malicious feature JSONs
dfs --cli ai train \
  --dataset "/datasets/mobile_malware_features.json" \
  --output "/models/malware_classifier.joblib"

# Predict threat probability for target APK
dfs --cli ai predict \
  --model "/models/malware_classifier.joblib" \
  --input "/cases/CASE-2026-001/derived/apk_features.json"
```

#### 3. Context-Aware Password Candidate Prediction
Analyzes extracted personal artifacts (names, usernames, birth dates, family members) to build a targeted wordlist for password recovery:
```bash
dfs --cli ai password \
  --input "/cases/CASE-2026-001/evidence/contacts.json" \
  --case-dir "/cases/CASE-2026-001"
```

---

## 5. End-to-End Operational Playbooks

### 5.1 Playbook A: Seized Physical Device Forensic Ingestion

**Objective:** Complete a forensically sound, courtroom-ready acquisition and analysis of a seized Android device.

```
┌────────────────────────────────────────────────────────────────────────┐
│                   Playbook A: Acquisition Workflow                     │
│                                                                        │
│  [Step 1: Secure Isolation] ───────► Place device in Faraday bag       │
│                                      Enable Airplane Mode, prevent lock│
│                                                                        │
│  [Step 2: Workspace Setup]  ───────► dfs case init                     │
│                                      Create signed manifest & folders  │
│                                                                        │
│  [Step 3: Forensic Snapshot]───────► dfs forensics snapshot --encrypt  │
│                                      Capture encrypted raw state       │
│                                                                        │
│  [Step 4: Evidence Extract] ───────► dfs extract all                   │
│                                      Pull SMS, calls, browser, media   │
│                                                                        │
│  [Step 5: Recovery & Parse] ───────► dfs forensics recover & parse     │
│                                      Carve SQLite free pages & WAL     │
│                                                                        │
│  [Step 6: Timeline & Report]───────► dfs forensics timeline            │
│                                      dfs report generate --sign-key    │
└────────────────────────────────────────────────────────────────────────┘
```

#### Execution Steps:

```bash
# Step 1: Initialize the case workspace
dfs --cli case init \
  --case-id "CASE-2026-88" \
  --examiner "Investigator C. Vance" \
  --title "Financial Fraud Device Ingestion" \
  --target-serial "3A141JEHN" \
  --output "/cases/CASE-88"

# Step 2: Create an encrypted forensic baseline snapshot
dfs --cli forensics snapshot \
  -s "3A141JEHN" \
  --full \
  --encrypt \
  --case-dir "/cases/CASE-88"

# Step 3: Execute full evidence acquisition
dfs --cli extract all \
  -s "3A141JEHN" \
  --case-dir "/cases/CASE-88"

# Step 4: Carve deleted records from messaging databases
dfs --cli forensics recover \
  "/cases/CASE-88/evidence/sms_raw.db" \
  --case-dir "/cases/CASE-88"

# Step 5: Build unified timeline
dfs --cli forensics timeline \
  --case-dir "/cases/CASE-88" \
  --output "/cases/CASE-88/derived/timeline.json"

# Step 6: Verify workspace integrity and generate signed report
dfs --cli report integrity --case-dir "/cases/CASE-88"

dfs --cli report generate \
  --case-dir "/cases/CASE-88" \
  --format html \
  --template technical \
  --sign-key "SIGNING_KEY_SECURE_9821"
```

---

### 5.2 Playbook B: Mobile Application Security & Penetration Testing

**Objective:** Audit an Android banking application against OWASP MASTG requirements.

#### Execution Steps:

```bash
# Step 1: Pull target APK from test device
dfs --cli apk pull \
  -s "3A141JEHN" \
  --package "com.securebank.app" \
  --output "./audits/securebank.apk"

# Step 2: Run static security audit and secrets scan
dfs --cli apk analyze "./audits/securebank.apk"
dfs --cli apk secrets "./audits/securebank.apk"

# Step 3: Decompile application for code review
dfs --cli apk decompile "./audits/securebank.apk" \
  --mode hybrid \
  --output "./audits/decompiled_src"

# Step 4: Deploy runtime SSL certificate unpinning hook
dfs --cli runtime hook \
  -s "3A141JEHN" \
  --app "com.securebank.app" \
  --script ssl_unpinning

# Step 5: Capture network traffic to discover backend API endpoints
dfs --cli network capture \
  -s "3A141JEHN" \
  --duration 45 \
  --output "./audits/traffic.pcap"

dfs --cli network api-discovery "./audits/traffic.pcap"

# Step 6: Search live process memory for sensitive plaintext tokens
dfs --cli runtime memory search \
  -s "3A141JEHN" \
  --app "com.securebank.app" \
  --pattern "Bearer "
```

---

### 5.3 Playbook C: Incident Response & Mobile Malware Triage

**Objective:** Triage a suspected compromised Android device to detect spyware and C2 beacons.

#### Execution Steps:

```bash
# Step 1: Audit device configuration and boot state
dfs --cli security selinux -s "3A141JEHN"
dfs --cli security bootloader -s "3A141JEHN"

# Step 2: Sweep installed applications for suspicious packages
dfs --cli security sweep -s "3A141JEHN" --output "./ir/installed_apps.json"

# Step 3: Scan device filesystem with YARA-X rules
dfs --cli security malware -s "3A141JEHN" --rules "./rules/mobile_spyware.yar"

# Step 4: Interrogate kernel build against known vulnerabilities
dfs --cli intel cve --kernel "5.4.147-android" --spl "2022-01-01"

# Step 5: Capture network traffic and query external C2 addresses against VirusTotal
dfs --cli network capture -s "3A141JEHN" --duration 60 --output "./ir/ir_traffic.pcap"
dfs --cli network api-discovery "./ir/ir_traffic.pcap" --output "./ir/endpoints.json"
# (Operators review endpoints.json and query suspicious IP addresses with dfs intel virustotal ip <IP>)
```

---

### 5.4 Playbook D: Locked Device Credential Recovery

**Objective:** Recover lock-screen credentials (PIN or gesture pattern) from an acquired device dump.

#### Execution Steps:

```bash
# Step 1: Locate gesture pattern hash file (system lock settings)
# Typically: /data/system/gesture.key or gatekeeper.gesture.key
# (Assuming hash extracted during physical dump)

# Step 2: Crack gesture pattern
dfs --cli crack gesture \
  --hash "e649ef2433ff4b55c2d3a39e7bf3d944c66c89be"

# Step 3: If PIN hash is extracted instead, run parallel brute-forcing
dfs --cli crack pin \
  --hash "a88e7b99c7d413349942a608fc23f66c0fc981d3" \
  --algo sha1 \
  --length 6

# Step 4: Extract saved Wi-Fi networks to cross-reference location history
dfs --cli crack wifi -s "3A141JEHN"
```

---

## 6. Troubleshooting & Diagnostic Guide

### 1. ADB Device Status: `unauthorized`
- **Cause:** Host machine's ADB RSA key is not trusted by the Android device.
- **Remedy:** Unlock device screen, verify prompt *"Allow USB debugging?"*, check *"Always allow"*, and select **Allow**. If prompt fails to appear:
  ```bash
  adb kill-server
  adb start-server
  ```
  Disconnect and reconnect the USB cable.

### 2. ADB Device Status: `offline`
- **Cause:** Flaky USB cable, insufficient hub power, or crashed `adbd` daemon on device.
- **Remedy:** Reconnect to a rear motherboard USB port, avoid unpowered hubs, and toggle Airplane Mode on the target.

### 3. TUI Displays: *"Native extension `dfs_core` not found"*
- **Cause:** Virtual environment lacks compiled Rust PyO3 bindings.
- **Remedy:** Rebuild the extension with Maturin:
  ```bash
  maturin develop --release
  ```

### 4. Terminal Corruption on Exit
- **Cause:** Process killed via `SIGKILL` (`kill -9`) before crossterm cleanup handlers executed.
- **Remedy:** Run the standard terminal reset command:
  ```bash
  stty sane
  # Or on Unix:
  reset
  ```

### 5. Frida Fails to Attach: *"Unable to find process with name..."*
- **Cause:** App is not running, package name is misspelled, or `frida-server` architecture does not match target device.
- **Remedy:**
  1. Verify `frida-server` is running as root on target:
     ```bash
     adb shell "su -c ps -A | grep frida"
     ```
  2. Use `-f` spawn mode instead of attach mode:
     ```bash
     dfs --cli runtime hook -s <SERIAL> --app <PKG> --script ssl_unpinning
     ```

### 6. SQLite Recovery Fails: *"database is locked"*
- **Cause:** Another process holds an active write transaction lock on the database file.
- **Remedy:** Create an offline copy of both `.db`, `.db-wal`, and `.db-shm` files to an isolated directory before running `dfs forensics recover`.

---

## 7. Appendix: Command Quick Reference Sheet

```bash
# ==========================================
# DIAGNOSTICS & SYSTEM READINESS
# ==========================================
dfs --cli health                              # Quick core sanity check
dfs --cli doctor                              # Full dependency & environment audit
dfs --cli features                            # Display capability maturity matrix
dfs --cli actions                             # Dump complete action catalog (text/json)

# ==========================================
# DEVICE MANAGEMENT
# ==========================================
dfs --cli device list                         # List connected ADB devices
dfs --cli device connect <IP:PORT>            # Connect ADB over network socket
dfs --cli device info -s <SERIAL>             # Display hardware and system properties

# ==========================================
# CASE WORKSPACE MANAGEMENT
# ==========================================
dfs --cli case init --case-id <ID> ...        # Create new isolated case workspace
dfs --cli case manifest --case-dir <DIR>      # View manifest and artifact inventory
dfs --cli case artifacts --case-dir <DIR>     # Filter and search case artifacts
dfs --cli case lineage --case-dir <DIR> ...   # Trace artifact parent-child lineage
dfs --cli case graph --case-dir <DIR>         # Render ASCII artifact derivation graph
dfs --cli case export --case-dir <DIR> ...    # Package sealed case bundle archive

# ==========================================
# EVIDENCE ACQUISITION & EXTRACTION
# ==========================================
dfs --cli extract sms -s <SERIAL>             # Extract SMS and MMS messages
dfs --cli extract contacts -s <SERIAL>        # Extract contact address book
dfs --cli extract call-logs -s <SERIAL>       # Extract call logs and durations
dfs --cli extract browser -s <SERIAL> ...     # Extract Chrome or Firefox history
dfs --cli extract messaging -s <SERIAL> ...   # Extract WhatsApp, Signal, or Telegram
dfs --cli extract location -s <SERIAL>        # Extract GPS, cell, and Wi-Fi geo caches
dfs --cli extract media -s <SERIAL>           # Extract photos and video with EXIF
dfs --cli extract all -s <SERIAL>             # Run full automated extraction sweep

# ==========================================
# FORENSICS & RECONSTRUCTION
# ==========================================
dfs --cli forensics snapshot -s <SERIAL> ...  # Create raw or AES-256-GCM snapshot
dfs --cli forensics sqlite <PATH>             # SQLite structure (--deep: exact counts + integrity check)
dfs --cli forensics recover <PATH>            # Carve deleted rows from SQLite/WAL
dfs --cli forensics timeline --case-dir <DIR> # Compile unified chronological timeline
dfs --cli forensics artifacts --dir <DIR>     # Ingest and parse directory (ALEAPP)
dfs --cli forensics carve <IMAGE_PATH> ...    # Carve files from raw disk images

# ==========================================
# CREDENTIAL RECOVERY & CRACKING
# ==========================================
dfs --cli crack pin --hash <H> --algo <A>     # Rust-accelerated numeric PIN crack
dfs --cli crack password --hash <H> ...       # Multi-threaded dictionary attack
dfs --cli crack password-rules --hash <H> ... # Dictionary attack with rule mutations
dfs --cli crack gesture --hash <SHA1>         # Android gesture.key pattern solver
dfs --cli crack wifi -s <SERIAL>              # Extract stored Wi-Fi credentials
dfs --cli crack keystore -s <SERIAL>          # Enumerate Keystore hardware keys
dfs --cli crack passkey -s <SERIAL>           # Extract WebAuthn FIDO2 passkeys

# ==========================================
# STATIC & DYNAMIC APK REVERSE ENGINEERING
# ==========================================
dfs --cli apk pull -s <SERIAL> --package <P>  # Pull installed base APK from device
dfs --cli apk decompile <APK> --mode auto     # Decompile APK (hybrid, jadx, apktool)
dfs --cli apk manifest <APK>                  # Audit AndroidManifest.xml
dfs --cli apk permissions <APK>               # Risk-score requested permissions
dfs --cli apk secrets <APK>                   # Scan for hardcoded tokens and API keys
dfs --cli apk scan <APK> --rules <YAR>        # YARA-X compiled rule scanning
dfs --cli apk analyze <APK>                   # Full static triage analysis

# ==========================================
# FRIDA DYNAMIC RUNTIME HOOKING
# ==========================================
dfs --cli runtime hook -s <S> --script ssl... # Inject SSL unpinning or root bypass
dfs --cli runtime trace -s <S> --class <C>    # Trace live Java/native method calls
dfs --cli runtime memory search -s <S> ...    # Scan process memory for string/pattern
dfs --cli runtime memory dump -s <S> ...      # Dump live process memory heap

# ==========================================
# SECURITY AUDIT & THREAT INTELLIGENCE
# ==========================================
dfs --cli security scan -s <SERIAL>           # Run baseline device posture audit
dfs --cli security selinux -s <SERIAL>        # Verify SELinux policy mode
dfs --cli security bootloader -s <SERIAL>     # Query bootloader lock & AVB state
dfs --cli security sweep -s <SERIAL>          # Audit all installed applications
dfs --cli intel virustotal file <HASH>        # Query file reputation on VirusTotal
dfs --cli intel otx reputation <INDICATOR>    # Query AlienVault OTX pulses
dfs --cli intel cve --kernel <K> --spl <SPL>  # Correlate kernel & patch against CVEs

# ==========================================
# NETWORK & CRYPTO FORENSICS
# ==========================================
dfs --cli network capture -s <SERIAL> ...     # Capture network traffic via tcpdump
dfs --cli network summarize <PCAP>            # Summarize protocol distribution
dfs --cli network api-discovery <PCAP>        # Extract observed API endpoints
dfs --cli crypto_wallet wallet <DB> --lookup  # Parse wallet DB and enrich balances

# ==========================================
# REPORTING & CHAIN OF CUSTODY
# ==========================================
dfs --cli report generate --case-dir <DIR> ...# Render HTML/PDF forensic reports
dfs --cli report chain-of-custody --case-dir <DIR>  # Formal chain of custody receipt
dfs --cli report integrity --case-dir <DIR>   # Recalculate & verify artifact hashes
dfs --cli report certify --case-dir <DIR>     # FRE 902(14) certification, detached-signable
```

---
*KokertechDFS User Manual &bull; Confidential &bull; For Authorized Personnel Only*
