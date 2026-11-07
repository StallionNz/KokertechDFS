# KokertechDFS

<p align="center">
  <strong>Devices. Forensics. Security.</strong><br>
  <em>Next-generation Android security research, digital forensics, and ethical penetration testing workstation.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.4.1-00FF41.svg?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/python-3.12+-3776AB.svg?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/rust-2021%20edition-DEA584.svg?style=flat-square&logo=rust&logoColor=white" alt="Rust">
  <img src="https://img.shields.io/badge/gui-PySide6%20%2F%20Qt-41CD52.svg?style=flat-square&logo=qt&logoColor=white" alt="Qt">
  <img src="https://img.shields.io/badge/tui-Ratatui-FF6B6B.svg?style=flat-square" alt="Ratatui">
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-blue.svg?style=flat-square" alt="Platform">
  <img src="https://img.shields.io/badge/manual-USER__MANUAL.md-blueviolet.svg?style=flat-square" alt="User Manual">
</p>

> [!TIP]
> **Looking for the exhaustive operator handbook?**  
> Check out the complete [**KokertechDFS User Manual (docs/USER_MANUAL.md)**](docs/USER_MANUAL.md) for in-depth lab setup instructions, detailed module-by-module procedures, playbooks, troubleshooting guides, and command reference sheets.

---

## Table of Contents

- [Overview](#overview)
- [Operator & User Manual (`docs/USER_MANUAL.md`)](docs/USER_MANUAL.md)
- [Generated Module Reference (`docs/MODULES_REFERENCE.md`)](docs/MODULES_REFERENCE.md)
- [Generated Repository Graph Map (`docs/REPO_GRAPH_MAP.md`)](docs/REPO_GRAPH_MAP.md)
- [Architecture & Tech Stack](#architecture--tech-stack)
- [Operator Interfaces](#operator-interfaces)
  - [1. Desktop GUI (`kokertechdfs`)](#1-desktop-gui-kokertechdfs)
  - [2. Interactive Terminal UI (`dfs`)](#2-interactive-terminal-ui-dfs)
  - [3. Scriptable Headless CLI (`dfs --cli`)](#3-scriptable-headless-cli-dfs---cli)
  - [4. Interactive Menu (`dfs interactive`)](#4-interactive-menu-dfs-interactive)
  - [5. PowerShell Module (`Dfs.psm1`)](#5-powershell-module-dfspsm1)
- [Core Capabilities & Services](#core-capabilities--services)
  - [Evidence Acquisition & Extraction](#evidence-acquisition--extraction)
  - [Forensics & Investigation Engine](#forensics--investigation-engine)
  - [Credential Recovery & Cryptanalysis](#credential-recovery--cryptanalysis)
  - [Static & Dynamic APK Reverse Engineering](#static--dynamic-apk-reverse-engineering)
  - [Frida Dynamic Instrumentation](#frida-dynamic-instrumentation)
  - [Device Hardening & Security Audit](#device-hardening--security-audit)
  - [Threat Intelligence & Vulnerability Correlation](#threat-intelligence--vulnerability-correlation)
  - [Network Protocol Analysis & Capture](#network-protocol-analysis--capture)
  - [Cryptocurrency Wallet Forensics](#cryptocurrency-wallet-forensics)
  - [Offensive Security & Wireless Research](#offensive-security--wireless-research)
  - [Case Management & Chain of Custody](#case-management--chain-of-custody)
  - [AI & Machine Learning Acceleration](#ai--machine-learning-acceleration)
- [Prerequisites & System Requirements](#prerequisites--system-requirements)
- [Installation Guide](#installation-guide)
  - [Fast Setup with UV (Recommended)](#fast-setup-with-uv-recommended)
  - [Standard Setup with Pip & Maturin](#standard-setup-with-pip--maturin)
  - [Optional Dependency Bundles](#optional-dependency-bundles)
- [Quick Start Tutorial](#quick-start-tutorial)
- [PowerShell Integration](#powershell-integration)
- [Configuration Reference](#configuration-reference)
- [Legal & Ethical Disclaimer](#legal--ethical-disclaimer)
- [License](#license)

---

## Overview

**KokertechDFS** (Engine: `dfs`, GUI: `kokertechdfs`) is an enterprise-grade, high-performance security research, digital forensics, and penetration testing suite tailored specifically for Android mobile devices, application binaries, and raw system artifacts.

Designed to bridge the gap between digital forensics incident response (DFIR) investigators, mobile security auditors, and exploit researchers, KokertechDFS replaces fragmented scripts with an integrated, cohesive workbench. It delivers:

- **End-to-End Forensic Integrity**: Strict chain-of-custody enforcement, cryptographic hash sealing (SHA-256), immutable case manifests, and court-admissible audit reports.
- **High-Throughput Rust Acceleration**: Time-critical operations—such as multi-threaded PIN and dictionary attacks, YARA-X rule scanning, Aho-Corasick pattern matching, PCAP dissection, and SQLite bulk extraction—execute through native Rust extensions.
- **Unified Action Catalog**: A contract-driven action matrix guaranteeing exact capability parity across Desktop GUI, Terminal TUI, Headless CLI, and PowerShell environments.
- **Deep Android Introspection**: Hardware-backed Keystore inspection, SELinux enforcement profiling, bootloader state analysis, live memory dumping, and zero-click wireless research vectors.

---

## Architecture & Tech Stack

KokertechDFS utilizes a high-performance **polyglot architecture**:

```
 ┌────────────────────────────────────────────────────────────────────────┐
 │                           Operator Surfaces                            │
 │  ┌────────────────┐  ┌────────────────┐  ┌───────────────┐  ┌────────┐ │
 │  │ Desktop GUI    │  │ Terminal TUI   │  │ Headless CLI  │  │ PWSH   │ │
 │  │ (PySide6 / Qt) │  │ (Ratatui/Rust) │  │ (Click/Rich)  │  │ Module │ │
 │  └───────┬────────┘  └───────┬────────┘  └───────┬───────┘  └───┬────┘ │
 └──────────┼───────────────────┼───────────────────┼──────────────┼──────┘
            │                   │                   │              │
            ▼                   ▼                   ▼              ▼
 ┌────────────────────────────────────────────────────────────────────────┐
 │              Shared Action Registry & Contract Dispatcher               │
 └──────────────────────────────────┬─────────────────────────────────────┘
                                    │
            ┌───────────────────────┴────────────────────────┐
            ▼                                                ▼
 ┌────────────────────────────────────┐   ┌───────────────────────────────┐
 │       Python Orchestration         │   │      Rust Native Core         │
 │              (dfs)                 │   │     (dfs-core / PyO3)         │
 ├────────────────────────────────────┤   ├───────────────────────────────┤
 │ • Case Workspace & Lineage         │   │ • Rayon Multi-Core Cracker    │
 │ • ADB Transport & Protocol Client  │   │ • Ring Cryptographic Primitives│
 │ • Forensic Parsers (ALEAPP-compat) │   │ • YARA-X Fast Binary Scanner  │
 │ • Frida Dynamic Hooking & Scripts  │   │ • Goblin ELF/DEX Header Parser│
 │ • Static APK Inspection & Decompile│◄─►│ • Aho-Corasick Signature Match│
 │ • Threat Intelligence (VT / OTX)   │   │ • SQLite Bulk Ingestion Engine│
 │ • Reporting (HTML, PDF, JSON, CSV) │   │ • 802.11 / BT Frame Crafter   │
 │ • AI & Anomaly ML Models           │   │ • WPS Pixie Dust & PBKDF2 Crk │
 └────────────────────────────────────┘   └───────────────────────────────┘
```

- **Core Engine (`dfs`)**: Written in Python 3.12+, utilizing Pydantic v2 for robust validation, Click for command definitions, Structlog for structured event tracing, and DefusedXML for secure manifest processing.
- **Native Extension (`dfs-core`)**: Built with Rust (Edition 2021) via PyO3 0.28. Leverages `rayon` for data parallelism, `ring` for cryptography, `rusqlite` for SQLite operations, `goblin` for binary parsing, and `yara-x` for compiled rule evaluations.
- **Terminal UI (`dfs-tui`)**: Native Rust terminal UI crate built with `ratatui` and `crossterm`, embedded directly into the binary extension.
- **Desktop Application (`kokertechdfs`)**: Modern desktop GUI powered by PySide6 (Qt 6) featuring custom Matrix cyberpunk design tokens, asynchronous Qt threads, live device polling, and responsive triage workflows.

---

## Operator Interfaces

### 1. Desktop GUI (`kokertechdfs`)

Launch the desktop visual workstation:
```bash
kokertechdfs
```
- **Live Device Manager**: Real-time polling of connected ADB devices, connection status, battery, authorization state, and root privilege detection.
- **Cyberpunk / Matrix Theme**: JetBrains Mono typography, `#00FF41` terminal greens, high-contrast dark palette, and fluid animations.
- **Interactive Triage Wizard**: Quick-start templates to triage newly attached devices in minutes.
- **Case Manifest & Artifact Explorer**: Visual exploration of evidence files, generated reports, cryptographic hashes, and execution logs.

### 2. Interactive Terminal UI (`dfs`)

Launch the terminal user interface directly:
```bash
dfs
# or explicitly
dfs tui
```
- Built with **Ratatui** for instant sub-millisecond keyboard navigation.
- Comprehensive navigation across all catalog modules: Credentials, Extraction, Forensics, APK, Runtime, Network, Intelligence, and Exploitation.
- Real-time output streaming, parameter dialogs, and crash-resilient terminal restoration.

### 3. Scriptable Headless CLI (`dfs --cli`)

Fully scriptable command line interface suitable for automated analysis pipelines:
```bash
# General syntax
dfs --cli <module> <command> [options]

# Example: Run non-interactive device scan
dfs --cli security scan -s <DEVICE_SERIAL> --output scan.json
```

### 4. Interactive Menu (`dfs interactive`)

A guided, menu-driven terminal console for operators preferring linear prompts without the full TUI layout:
```bash
dfs interactive
```

### 5. PowerShell Module (`Dfs.psm1`)

Native PowerShell 5.1 & PowerShell 7+ integration providing tab completions for commands, options, connected device serials, and case paths:
```powershell
Import-Module .\scripts\Dfs.psm1
Get-DfsDevice
Start-DfsExtraction -Type sms -Serial <TAB> -CaseDir .\cases\CASE-001
```

---

## Core Capabilities & Services

### Evidence Acquisition & Extraction
- **Communications**: Extract SMS, MMS, contacts, and call logs directly from Android content providers.
- **Web History**: Automated extraction and normalization of Chrome and Firefox databases (browsing history, bookmarks, saved logins, cookies, and download logs).
- **Encrypted Messaging**: Targeted extraction pipelines for WhatsApp, Signal, and Telegram artifacts, local SQLite stores, media attachments, and keys.
- **Location & Geotags**: Extraction of cached cellular towers, Wi-Fi location caches, GPS records, and EXIF metadata from captured media files.
- **Comprehensive Sweep**: `dfs extract all` executes a coordinated extraction sequence and registers every artifact into the case manifest.

### Forensics & Investigation Engine
- **Forensic Snapshots**: Create raw or compressed archive snapshots of critical system partitions and user directories with optional AES-256-GCM encryption.
- **SQLite Deep Inspection**: Automated schema inspection, table export, WAL/journal sidecar recovery, and carvers for deleted database records.
- **Timeline Reconstruction**: Aggregate events across SMS, phone calls, web visits, chat timestamps, and file system modifications into a unified chronological investigation ledger.
- **Artifact Decoders**: Native parsers for Android Accounts, UsageStats (app activity patterns), Bluetooth pairing keys, Notification history, Protobuf records, and Wi-Fi networks.
- **ALEAPP Interoperability**: Ingest and correlate data from external ALEAPP forensic runs.

### Credential Recovery & Cryptanalysis
- **Offline PIN Brute-Forcing**: Rayon-accelerated numerical PIN recovery against SHA-1 and SHA-256 hashes.
- **Dictionary & Rule Mutations**: High-speed dictionary cracking with configurable suffix rules and mutations.
- **Pattern Gesture Solver**: Android `gesture.key` recovery using optimized SHA-1 rainbow patterns with visual 3x3 matrix diagram output.
- **Device Credential Extraction**: Extract stored Wi-Fi passwords (`wpa_supplicant.conf` & Apex modules), Keystore aliases/metadata, and FIDO2/Passkey credentials.

### Static & Dynamic APK Reverse Engineering
- **Multi-Engine Decompilation**: Automated triage using `apktool`, `jadx`, raw ZIP extraction, or hybrid decompression pipelines.
- **Manifest Audit**: Comprehensive permission risk scoring, exported components analysis (Activities, Services, Broadcast Receivers, Content Providers), and intent filter mapping.
- **Secrets & Token Scanning**: High-speed regex and entropy scanning for API keys, AWS credentials, Google API tokens, private keys, and hardcoded connection strings.
- **OWASP MASTG Alignment**: Automated static checks mapped directly against OWASP Mobile Application Security Testing Guide categories.
- **YARA-X Signature Matching**: Scan compiled DEX files and native libraries using custom or bundled YARA rules.

### Frida Dynamic Instrumentation
- **Process Orchestration**: Spawn target packages in suspended states or attach directly to live running PIDs.
- **Built-in Security Bypasses**: Ready-to-use hooks for SSL Certificate Pinning bypass, Root Detection bypass, and Keystore crypto call tracing.
- **Memory Analysis**: Live process heap dumping, in-memory string search, and pattern matching.
- **Method Tracer**: Interactive tracing of Java and native method invocations with real-time JSONL event streaming.

### Device Hardening & Security Audit
- **System Posture Review**: Query and audit SELinux status (Enforcing / Permissive), verified boot state, and bootloader lock status.
- **Hardware Security Verification**: Determine support for ARM TrustZone, TEE, Keymaster, and StrongBox Keymint modules.
- **Attack Surface Audit**: Automatically discover open ports, exported content providers, vulnerable deep links, and package attack surfaces.
- **Installed Application Sweep**: Identify sideloaded applications, dangerous permission sets, and outdated SDK targets.

### Threat Intelligence & Vulnerability Correlation
- **Reputation Lookups**: Integrated querying for VirusTotal (hashes, domains, IPs, URLs) and AlienVault OTX pulses.
- **Threat Feeds**: Local IOC database with support for STIX / TAXII 2.1 external feed ingestion.
- **CVE Correlation**: Match detected Android kernel versions, security patch levels, and installed components against known CVEs.

### Network Protocol Analysis & Capture
- **On-Device Capture**: Remotely orchestrate `tcpdump` packet capture sessions over ADB.
- **PCAP / PCAPNG Analysis**: Parse raw capture files to extract DNS resolutions, HTTP sessions, and TLS handshakes.
- **API Endpoint Discovery**: Automatically reconstruct REST and RPC endpoints observed in network communications.

### Cryptocurrency Wallet Forensics
- **Wallet Artifact Discovery**: Automatically identify cryptocurrency wallet databases across application sandbox storage.
- **BIP-39 Mnemonic Phrase Scanner**: Scan disk and database dumps for 12/24-word seed phrases, validated against the official BIP-39 wordlist checksum algorithm.
- **Web3 Keystore Detection**: Detect JSON keystores (Ethereum/EVM) and enrich public addresses with balance and transaction metadata.

### Offensive Security & Wireless Research
> **Notice**: These capabilities are strictly governed by the internal Authorization Manager (`dfs exploit status`), supporting dry-run modes, lab verification scopes, and mandatory audit logging.
- **Vectors Supported**:
  - **ADB-over-TCP**: Discover open ADB network ports, authenticate, and obtain shell access.
  - **Bluetooth**: LMP/RFCOMM packet crafting, GATT service enumeration, and pairing validation.
  - **Wi-Fi**: 802.11 frame crafting (beacons, probe requests, association, deauthentication).
  - **WPS / WPA**: WPS PIN brute-forcing (standard and Pixie Dust accelerated), WPA/WPA2 4-way handshake capture and PBKDF2-SHA1 parallel dictionary cracking.
  - **Rogue AP / Hotspot**: Deploy rogue access points and capture simulated authentication traffic.
  - **USB & Backup Exploits**: Intent-based content extraction and backup password bypass routines.
  - **Zero-Click Research**: Research modules and payload delivery chains (including CVE-2025-48593).

### Case Management & Chain of Custody
- **Isolated Case Workspaces**: Dedicated folder hierarchies (`evidence/`, `derived/`, `reports/`) for each investigation.
- **Cryptographic Lineage**: Every artifact is tracked with its SHA-256 hash, creation timestamp, operator identity, parent lineage, and originating command.
- **Tamper Verification**: Built-in verification (`dfs report integrity`) detects any unauthorized file modification or data corruption.
- **Multi-Format Reporting**: Export court-ready reports in HTML, PDF, JSON, or CSV using Technical, Executive, or Chain-of-Custody templates.
- **Digital Signatures**: Sign forensic reports and evidence packages with HMAC-SHA256 digital seals.

### AI & Machine Learning Acceleration
- **Anomaly Detection**: Unsupervised multivariate anomaly detection over telemetry, system logs, and network behavior.
- **Malware Classifier**: Trainable scikit-learn models to classify APK threats based on extracted static permission and API call vectors.
- **Smart Password Predictor**: Personal-data-driven candidate generator that learns from extracted profile artifacts to build targeted wordlists.

---

## Prerequisites & System Requirements

- **Operating System**: Windows 10/11, Linux (Ubuntu, Debian, Fedora, Arch, Kali), or macOS (12+).
- **Python**: Version 3.12 or newer.
- **Rust Toolchain**: Rust 1.80+ (required if building the native extension from source).
- **Android Debug Bridge (ADB)**: Android SDK Platform-Tools must be installed and accessible in `PATH` (or configured via `dfs.toml`).
- **Optional Tools**:
  - `frida-tools` & target device running `frida-server` (for dynamic analysis).
  - `tcpdump` on the device (for live network packet capture).
  - `jadx` or `apktool` (for advanced APK decompilation).

---

## Installation Guide

### Fast Setup with UV (Recommended)

[`uv`](https://github.com/astral-sh/uv) provides rapid installation and deterministic dependency resolution:

```bash
# Clone the repository
git clone https://github.com/StallionNz/Dfs.git
cd Dfs

# Create environment and install base dependencies
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Build Rust extension and install in editable mode
uv pip install maturin
maturin develop

# Install the package with full feature extras
uv pip install -e ".[full]"
```

### Standard Setup with Pip & Maturin

```bash
# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Upgrade pip and install build dependencies
pip install --upgrade pip maturin

# Compile the native Rust core
maturin develop --release

# Install the project
pip install -e .
```

### Optional Dependency Bundles

KokertechDFS allows installing only the subsystems you require:

| Extra | Command | Included Tools & Purpose |
|---|---|---|
| **Base** | `pip install -e .` | Core CLI, TUI, Case Engine, ADB Client, Forensic Timelines |
| **GUI** | `pip install -e ".[dev]"` | PySide6 Desktop Workstation (`kokertechdfs`) |
| **APK** | `pip install -e ".[apk]"` | Androguard static APK and manifest analysis |
| **Frida** | `pip install -e ".[frida]"` | Frida dynamic hooking, memory tracing, SSL unpinning |
| **Threat Intel** | `pip install -e ".[threat-intel]"` | VirusTotal API (`vt-py`), AlienVault OTX (`OTXv2`) |
| **Network** | `pip install -e ".[network]"` | Scapy network capture and protocol analysis |
| **Machine Learning** | `pip install -e ".[ml]"` | Scikit-learn, NumPy, and Joblib anomaly/malware models |
| **PDF Reporting** | `pip install -e ".[pdf]"` | XHTML2PDF engine for printable forensic reports |
| **Full Suite** | `pip install -e ".[full]"` | Installs all optional forensic, APK, Frida, and intel tools |

---

## Quick Start Tutorial

### 1. Verify Environment & Diagnostics

Verify that all dependencies, compilers, and external binaries are healthy:
```bash
# Check core health
dfs --cli health

# Run comprehensive diagnostic doctor
dfs --cli doctor

# Inspect capability maturity matrix
dfs --cli features
```

### 2. Device Connectivity

Connect an Android device via USB with USB Debugging enabled:
```bash
# List all recognized ADB devices
dfs --cli device list

# Retrieve comprehensive hardware, OS, and build properties
dfs --cli device info -s <DEVICE_SERIAL>
```

### 3. Initialize a Forensic Case

Create a cryptographically tracked investigation workspace:
```bash
dfs --cli case init \
  --case-id "CASE-2026-001" \
  --examiner "Investigator Jane Doe" \
  --title "Mobile Malware Triage" \
  --target-serial <DEVICE_SERIAL> \
  --output ./cases/CASE-001
```

### 4. Extract Evidence

Extract primary device artifacts directly into the case workspace:
```bash
# Extract SMS and MMS messages
dfs --cli extract sms -s <DEVICE_SERIAL> --case-dir ./cases/CASE-001

# Extract Chrome browsing history and cookies
dfs --cli extract browser -s <DEVICE_SERIAL> --browser chrome --case-dir ./cases/CASE-001

# Or run a full extraction sweep
dfs --cli extract all -s <DEVICE_SERIAL> --case-dir ./cases/CASE-001
```

### 5. Build Timelines & Analyze

Reconstruct chronological events and analyze SQLite artifacts:
```bash
# Build a unified forensic timeline from extracted data
dfs --cli forensics timeline --case-dir ./cases/CASE-001

# Scan installed applications for high-risk permissions and anomalies
dfs --cli security sweep -s <DEVICE_SERIAL> --case-dir ./cases/CASE-001
```

### 6. Generate Legal Reports

Generate publication-ready forensic reports with digital signature verification:
```bash
# Generate interactive HTML report
dfs --cli report generate \
  --case-dir ./cases/CASE-001 \
  --format html \
  --template technical

# Verify workspace hash integrity
dfs --cli report integrity --case-dir ./cases/CASE-001
```

---

## PowerShell Integration

For Windows and cross-platform PowerShell users, KokertechDFS includes a rich PowerShell module (`Dfs.psm1`) with dynamic completion for device serials, extraction types, and case folders.

### Installation

```powershell
# Run the automated installer script from repository root
.\scripts\Install-DfsModule.ps1

# Or install for all users (Administrator required)
.\scripts\Install-DfsModule.ps1 -Scope AllUsers
```

### Native PowerShell Cmdlets

| Cmdlet | Description |
|---|---|
| `Get-DfsDevice` | Enumerates connected ADB devices and returns structured PowerShell objects |
| `New-DfsCase` | Initializes a new forensic workspace and case manifest |
| `Get-DfsCase` | Discovers and inspects existing case directories |
| `Start-DfsExtraction` | Performs device artifact extraction with serial tab completion |
| `Start-DfsSnapshot` | Creates an encrypted or raw forensic device snapshot |
| `Get-DfsTimeline` | Compiles and renders a chronological timeline |
| `New-DfsReport` | Generates HTML, PDF, CSV, or JSON investigation reports |

---

## Configuration Reference

KokertechDFS reads its configuration from `dfs.toml`. The engine looks for configuration files in the following order:
1. Environment variable: `DFS_CONFIG=/path/to/dfs.toml`
2. Current working directory: `./dfs.toml`
3. User home directory: `~/.config/dfs/dfs.toml` or `~/.dfs.toml`
4. System-wide configuration: `/etc/dfs.toml`

### Example `dfs.toml`:

```toml
# Logging Configuration
log_level = "INFO"          # DEBUG, INFO, WARNING, ERROR
log_format = "console"       # console, json

# Tool Paths
adb_path = "adb"            # Path to ADB binary (or absolute path)

# Concurrency & Rate Limiting
rate_limit_per_device = 10  # Max operations per second per device
rate_limit_global = 50      # Global operations per second

# Active Investigation Workspace (Optional default)
# active_case_id = "CASE-2026-001"
# active_case_dir = "./cases/CASE-001"
```

---

## Legal & Ethical Disclaimer

> [!CAUTION]
> **RESTRICTED USAGE NOTICE**
> 
> **KokertechDFS** is designed exclusively for authorized digital forensics, security auditing, academic research, and lawful law enforcement or incident response investigations.
> 
> - **Explicit Authorization Required**: Do NOT run exploitation, credential recovery, or wireless manipulation modules against devices, networks, or applications without prior written authorization from the legitimate owner.
> - **Compliance**: The user assumes all responsibility for complying with applicable local, national, and international laws (such as the CFAA, GDPR, and equivalent cybersecurity statutes).
> - **No Liability**: The authors and contributors accept no liability for damages or legal consequences arising from the misuse or deployment of this software.

---

## License

This project is licensed under the **GNU General Public License v3.0** (`GPL-3.0-only`). See the [`LICENSE`](LICENSE) file for complete terms and conditions.

---

<p align="center">
  <em>Developed by StallionNz &bull; Documentation at <a href="https://dfs.vercel.app">dfs.vercel.app</a></em>
</p>
