<!-- GENERATED FILE — DO NOT EDIT BY HAND.
     Source of truth: dfs-tui/src/app/catalog/*.rs
     Regenerate: ./.venv/Scripts/python.exe scripts/gen_modules_reference.py
     Drift check: ./.venv/Scripts/python.exe scripts/gen_modules_reference.py --check -->

# Module Reference

Every module and action the product ships, generated from the action catalogue that the desktop GUI, the Rust TUI and the headless CLI all read. The GUI opens this file from **Help** and with **F1**.

**15 modules · 122 actions.**

Module ids are the namespace prefix of every action id (`credentials.pin`).

## Contents

- [Credentials](#credentials) — `credentials` · 8 actions
- [Extraction](#extraction) — `extraction` · 8 actions
- [Forensics](#forensics) — `forensics` · 12 actions
- [Network](#network) — `network` · 3 actions
- [APK Analysis](#apk-analysis) — `apk` · 6 actions
- [Runtime](#runtime) — `runtime` · 13 actions
- [Security Audit](#security-audit) — `security` · 9 actions
- [Intelligence](#intelligence) — `intelligence` · 7 actions
- [Case Management](#case-management) — `case` · 17 actions
- [Diagnostics](#diagnostics) — `core` · 10 actions
- [AI](#ai) — `ai` · 4 actions
- [Crypto Wallet](#crypto-wallet) — `crypto` · 2 actions
- [Analysis](#analysis) — `analyze` · 1 actions
- [Plugins](#plugins) — `plugins` · 1 actions
- [Exploitation](#exploitation) — `exploit` · 21 actions

---

## Credentials

**id** `credentials` · **8 actions** · **status** best-effort · **requires** adb + device access

Recover or inspect lock-screen, Wi-Fi, and keystore secrets from the device.

> TUI credential recovery actions are device-side and can vary by Android version, OEM paths, and privileges.

**Operator notes**

- These actions are device-backed and are best run with the correct device already selected.
- Use them early when credential recovery may unlock richer later extraction steps.

| Action | id | What it does |
|---|---|---|
| PIN brute-force | `credentials.pin` | _(no description in the action catalogue)_ |
| Gesture recovery | `credentials.gesture` | _(no description in the action catalogue)_ |
| WiFi passwords | `credentials.wifi` | _(no description in the action catalogue)_ |
| Keystore listing | `credentials.keystore` | _(no description in the action catalogue)_ |
| Passkey export | `credentials.passkeys` | Export passkey-related artifacts into a managed evidence directory and case-linked manifest. |
| Offline PIN brute-force | `credentials.offline_pin` | _(no description in the action catalogue)_ |
| Offline password crack | `credentials.offline_password` | _(no description in the action catalogue)_ |
| Offline password with rules | `credentials.offline_password_rules` | _(no description in the action catalogue)_ |

**Action notes**

- **Offline PIN brute-force** — Offline brute-force uses Rust-accelerated search and does not require device connectivity. Provide the target password hash in hex format (e.g., SHA256 of the password). Specify PIN length based on your target's expected PIN format (typically 4-6 digits).
- **Offline password crack** — Dictionary attack requires a wordlist file path. Use common wordlists like rockyou.txt. Supports SHA1, SHA256, and SHA512 hash algorithms. Does not require device connectivity - runs entirely offline.
- **Offline password with rules** — Rule-based attack applies suffix mutations (e.g., adding numbers 1-100) to wordlist entries. Increase max_suffix for broader coverage (slower) or decrease for faster targeted search. Useful when standard dictionary attack fails but the password may be a common word with simple mutations.

---

## Extraction

**id** `extraction` · **8 actions** · **status** functional · **requires** adb + device access

Collect primary device evidence like messages, media, browser, and location artifacts.

> Primary extraction coverage is broad, but some app- and version-specific artifacts still vary in availability.

**Operator notes**

- Populate Case directory to auto-register evidence files in the case manifest.
- These outputs are good upstream inputs for forensics, security, AI, and reporting workflows.

| Action | id | What it does |
|---|---|---|
| SMS | `extraction.sms` | Extract SMS messages into structured evidence for review or correlation. |
| Contacts | `extraction.contacts` | Collect contacts from the device into reusable structured evidence. |
| Call logs | `extraction.call_logs` | Pull call history into case-ready evidence files for timeline work. |
| Browser | `extraction.browser` | Extract browser history, bookmarks, cookies, downloads, or passwords. |
| Messaging | `extraction.messaging` | Extract messaging records or app artifacts from WhatsApp, Signal, or Telegram. |
| Media + EXIF | `extraction.media` | Collect media records with EXIF metadata for location and activity review. |
| Location artifacts | `extraction.location` | Capture location artifacts or a current location snapshot from the device. |
| Extract all artifacts | `extraction.all` | _(no description in the action catalogue)_ |

**Action notes**

- **Extract all artifacts** — Bulk extraction collects SMS, contacts, call logs, Chrome history, media with EXIF, and location artifacts in one operation. Each category is saved separately in the output directory with consistent naming. Individual category failures are captured but don't stop the overall extraction - check results for any errors.

---

## Forensics

**id** `forensics` · **12 actions** · **status** functional · **requires** local files; some workflows also need adb/device access

Turn raw evidence into snapshots, correlations, timelines, and investigator-ready reports.

> Offline SQLite, parse, timeline, and correlation flows are stronger than snapshot-style operations; recovery remains best-effort but now inspects WAL/journal sidecars too.

**Operator notes**

- Use case-aware outputs to keep derived artifacts tied to their original evidence.
- Timeline and parse now accept broader evidence families, so one case workspace can move from extraction to investigator review without leaving the TUI.
- Generate report, integrity verification, and chain-of-custody can all reuse managed case inventory or the TUI's latest JSON result.

| Action | id | What it does |
|---|---|---|
| Snapshot | `forensics.snapshot` | Create a device snapshot suitable for later forensic preservation and review. |
| SQLite analyzer | `forensics.sqlite` | Analyze a SQLite database with schema, pragma, sidecar, and sample-row context. |
| Timeline | `forensics.timeline` | Normalize SMS, calls, browser, messaging, media, location, and parsed artifacts into a timeline report. |
| Parse artifact directory | `forensics.parse` | Parse artifact directories into structured families plus protobuf and app-data previews. |
| Import ALEAPP artifacts | `forensics.import_aleapp` | Import ALEAPP output into normalized artifact families so timeline and reporting workflows can consume it directly. |
| Decode protobuf blob | `forensics.decode_protobuf` | Decode protobuf blobs into nested field summaries for triage, correlation, and artifact review. |
| Correlate artifacts | `forensics.correlate` | Correlate multiple JSON artifacts into a combined investigative view. |
| Recover deleted | `forensics.recover` | Attempt recovery of deleted fragments from SQLite, WAL, and rollback-journal data. |
| Carve deleted files | `forensics.carve` | _(no description in the action catalogue)_ |
| Generate report | `report.generate` | Render case artifacts into an HTML, PDF, JSON, or CSV report with case-aware evidence and integrity context. |
| Chain of custody | `report.chain_of_custody` | Generate a chain-of-custody ledger from explicit evidence paths or the active case manifest. |
| Integrity report | `report.integrity` | Verify registered case artifacts against their recorded hashes and emit an operator-facing integrity report. |

**Action notes**

- **Generate report** — Reports can be generated from a case-aware artifacts JSON input or inline data_json. Leave Output blank with Case directory set to derive a report path automatically. If PDF backends are unavailable, Result view now calls that out and the CLI can degrade to an HTML fallback path.
- **Chain of custody** — Leave Evidence blank with Case directory set to derive the ledger directly from registered artifacts. Use this before bundle export when you need a reviewer-ready custody summary without leaving the TUI.
- **Integrity report** — Integrity verification compares the current workspace files against hashes already recorded in the case manifest. Use JSON output for automation or text output for operator-facing review and export packets.

---

## Network

**id** `network` · **3 actions** · **status** mixed · **requires** dfs[network]; capture also needs root + tcpdump

Capture and summarize device network traffic for communications and API analysis.

> Derived PCAP analysis is gated by extras, while capture additionally depends on device privileges and tooling.

**Operator notes**

- Capture PCAP first when you need raw evidence, then summarize or discover APIs from it.
- Case-aware outputs keep PCAPs and derived summaries in the same investigation workspace.

| Action | id | What it does |
|---|---|---|
| Capture PCAP | `network.capture` | Capture network traffic from the device into a PCAP evidence file. |
| Summarize PCAP | `network.summarize` | Summarize a PCAP into a structured network activity overview. |
| API discovery | `network.api_discovery` | Identify likely API endpoints and hosts from captured network traffic. |

---

## APK Analysis

**id** `apk` · **6 actions** · **status** dependency-gated · **requires** dfs[apk]

Inspect APKs for permissions, vulnerabilities, decompilation output, and YARA findings.

> Useful today for real static triage and decompile orchestration, but still below full MobSF/Androguard replacement depth.

**Operator notes**

- Analyze, permissions, and vulnerability now expose richer manifest, signing, code-signal, and risk drill-down data in Result View.
- Decompile is directory-oriented while still emitting structured stage/posture metadata for the generated outputs.
- Set Case directory to keep APK findings under derived artifacts for later reporting.

| Action | id | What it does |
|---|---|---|
| DEX headers | `apk.dex` | _(no description in the action catalogue)_ |
| Permissions | `apk.permissions` | Score manifest permissions and highlight risky APK permission combinations. |
| Analyze | `apk.analyze` | Perform deeper APK analysis with component/export/deeplink/provider, string, signing, and combined risk output. |
| Decompile | `apk.decompile` | Extract APK contents and optionally drive apktool/jadx pipelines when those tools are available. |
| Vulnerability | `apk.vulnerability` | Generate a combined APK vulnerability summary with findings, OWASP mapping, library CVE correlation, and risk scoring. |
| YARA scan | `apk.scan` | Run YARA rules against an APK and persist the resulting matches. |

**Action notes**

- **DEX headers** — Extracts DEX header information including magic number, version, checksum, and section sizes. Works on both APK files (extracts all embedded DEX files) and standalone .dex files. Useful for verifying DEX integrity and detecting multi-dex APKs.

---

## Runtime

**id** `runtime` · **13 actions** · **status** dependency-gated · **requires** dfs[frida] + Frida server

Launch and manage Frida-backed runtime sessions, saved scripts, and memory workflows against an app.

> Managed session workflows now exist, but success still depends on Frida target compatibility and device/server readiness.

**Operator notes**

- Managed runtime sessions require Case directory so dfs can persist script snapshots, JSONL event streams, and reconnect state.
- Use Preflight before launch when you need an operator check for Frida readiness, attach mode, and target visibility.

| Action | id | What it does |
|---|---|---|
| Start hook session | `runtime.hook` | Start a named managed hook session, persist the script snapshot, and keep lifecycle controls available. |
| Start SSL bypass session | `runtime.bypass_ssl` | Launch a managed SSL-bypass runtime session with reconnectable Frida state and saved artifacts. |
| Load built-in script | `runtime.load_builtin_script` | _(no description in the action catalogue)_ |
| Start root bypass session | `runtime.bypass_root` | Launch a managed root-bypass runtime session and persist its script, log, and summary artifacts. |
| Start trace session | `runtime.trace` | Start a managed trace session for a class or method and keep reload/reconnect controls available. |
| Preflight | `runtime.preflight` | Run a Frida/operator preflight before starting or reconnecting a managed runtime session. |
| Session inventory | `runtime.sessions` | Query the saved runtime session inventory for the active case. |
| Session detail | `runtime.session` | Inspect one managed runtime session, including its recent event tail and saved scripts. |
| Reload session script | `runtime.session_reload` | Hot-reload the active script for a managed runtime session and save a new script snapshot. |
| Reconnect session | `runtime.session_reconnect` | Reconnect a managed runtime session using its saved app, script, and attach-mode context. |
| Stop session | `runtime.session_stop` | Stop a managed runtime session and persist the final stopped state. |
| Memory search | `runtime.memory_search` | Search process memory for a string or hex pattern and save the hits. |
| Heap dump | `runtime.heap_dump` | Trigger a heap dump on-device and optionally save a local summary JSON. |

**Action notes**

- **Start trace session** — These launch managed sessions instead of one-shot previews, so Case directory is required for persistence. Each run saves a script snapshot, JSONL event stream, summary JSON, and reconnectable session metadata.
- **Preflight** — Use this before launch when you need a quick signal on Frida bindings, target visibility, and attach-vs-spawn readiness. Optional Session kind adds compatibility guidance for trace, SSL bypass, root bypass, and similar runtime workflows. Preflight is diagnostic only; it does not create or mutate a managed session.
- **Session detail** — Session inventory and detail stay scoped to the active case workspace. Detail output includes recent event lines plus the saved script inventory for hot-reload workflows.
- **Stop session** — These controls operate on a previously saved managed runtime session in the active case. Reload saves a new script snapshot; reconnect restores the saved target/script pair; stop finalizes the session state.
- **Memory search** — Enable Hex pattern when the search input should be treated as a hex byte sequence. Case directory stores the search results as a derived artifact for later review.
- **Heap dump** — Remote output stays on-device; Result output stores the local summary JSON. Case directory auto-derives the local result path when Result output is left blank.

---

## Security Audit

**id** `security` · **9 actions** · **status** functional · **requires** adb + device access

Assess device posture, malware indicators, and hardening signals from collected artifacts.

> Security review flows are now better structured for exported-surface triage, OWASP/MASTG mapping, and SELinux posture review, but they still reflect target-device access and privilege levels.

**Operator notes**

- Most actions emit structured JSON findings that are easy to fold into reports or later review.
- Use Case directory to persist security outputs as derived artifacts in the manifest.

| Action | id | What it does |
|---|---|---|
| Device audit | `security.audit` | Run a high-level device security audit and preserve the findings. |
| SELinux status | `security.selinux` | Collect SELinux enforcement, domain, AVC-denial, and remediation posture details from the device. |
| Malware scan | `security.malware` | Run a YARA-backed malware scan against a target file or artifact. |
| Network scan | `security.network_scan` | Inspect DNS, cache, and listening sockets for device network exposure. |
| Bootloader | `security.bootloader` | Review bootloader state and related device security posture. |
| Hardware security | `security.hardware` | Inspect TEE and hardware-backed security characteristics. |
| Attack surface | `security.attack_surface` | Assess exported components, deep links, and providers from APK evidence with optional safe live-device probes. |
| Installed app sweep | `security.app_sweep` | Sweep installed apps, pull each APK, and rank the results by finding severity so the riskiest apps surface first. |
| OWASP MASTG mapping | `security.owasp` | Map extracted findings to OWASP Mobile and MASTG categories with evidence-aware coverage details. |

**Action notes**

- **SELinux status** — Use this when device posture matters to later runtime or forensic conclusions, not just as a one-line getenforce check. Recent AVC denials are most useful when paired with the exact workflow you were exercising on-device.
- **Attack surface** — Provide APK analysis JSON when you want richer component/deep-link/provider context without re-running APK analysis. Add Package + Serial only when you want safe live package-manager probes layered onto the static report.
- **Installed app sweep** — Leave Packages blank to sweep every app installed from an unvetted source; name packages or installers to narrow it. Enable Include store-installed apps only when a full-device sweep is worth the wait; store apps are skipped by default. App limit caps how many apps are scanned; the ranked result carries every scanned app, highest score first. Case directory stores the ranked sweep as a derived security artifact for later review.
- **OWASP MASTG mapping** — This works best on APK-analysis or attack-surface JSON so evidence links survive into the mapping output. Use the result to decide which MASTG families deserve deeper manual validation before reporting.

---

## Intelligence

**id** `intelligence` · **7 actions** · **status** mixed · **requires** base install; some sources also need extras or API keys

Correlate artifacts and identifiers against IOC, CVE, VirusTotal, OTX, STIX, and TAXII sources.

> Local IOC/CVE-style helpers are broader than the external-intelligence lookups that require services and credentials.

**Operator notes**

- These lookups are best used after extraction or forensics has produced stable indicators to enrich.
- Some actions are external-intelligence oriented, so expect them to complement rather than replace local evidence.

| Action | id | What it does |
|---|---|---|
| IOC detection | `intelligence.ioc` | _(no description in the action catalogue)_ |
| CVE correlation | `intelligence.cve` | _(no description in the action catalogue)_ |
| VirusTotal lookup | `intelligence.virustotal` | _(no description in the action catalogue)_ |
| Android/kernel CVE risk | `intelligence.cve_risk` | _(no description in the action catalogue)_ |
| OTX reputation | `intelligence.otx` | _(no description in the action catalogue)_ |
| STIX feed | `intelligence.stix` | _(no description in the action catalogue)_ |
| TAXII feed | `intelligence.taxii` | _(no description in the action catalogue)_ |

---

## Case Management

**id** `case` · **17 actions** · **status** functional · **requires** base install

Create, inspect, search, and export case workspaces that track evidence lineage.

> Case workspace primitives are real today, but resumable jobs and deeper persistent execution are still ahead.

**Operator notes**

- Init workspace first, then reuse the same Case directory across later case-aware actions.
- Summary, Artifact search, Lineage graph, and Export bundle help review the case without leaving the TUI.

| Action | id | What it does |
|---|---|---|
| Init workspace | `case.init` | Create a structured case workspace and seed its manifest metadata. |
| Summary | `case.summary` | Summarize the current case manifest, metadata, and artifact counts. |
| Lineage graph | `case.graph` | _(no description in the action catalogue)_ |
| Artifact search | `case.artifacts` | Search or filter artifacts already registered in a case workspace. |
| Artifact detail | `case.artifact` | Inspect a registered artifact by ID or path. |
| Artifact lineage | `case.lineage` | Inspect parent-child lineage for a registered artifact by ID or path. |
| Export bundle | `case.export` | Bundle a case workspace for sharing, archival, or offline review. |
| Enrichment bundle | `case.enrich` | Run bundled network, intelligence, and AI enrichment over matching case artifacts. |
| Register artifact | `case.register` | _(no description in the action catalogue)_ |
| Job history | `case.jobs` | _(no description in the action catalogue)_ |
| Job detail | `case.job` | _(no description in the action catalogue)_ |
| Resume job | `case.resume_job` | _(no description in the action catalogue)_ |
| Retry job | `case.retry_job` | _(no description in the action catalogue)_ |
| Cancel job | `case.cancel_job` | _(no description in the action catalogue)_ |
| Runtime sessions | `case.runtime_sessions` | _(no description in the action catalogue)_ |
| Chain of custody | `case.chain_of_custody` | _(no description in the action catalogue)_ |
| Integrity report | `case.integrity` | _(no description in the action catalogue)_ |

**Action notes**

- **Init workspace** — Use a stable case path so later actions can register into the same manifest. Set examiner and description early to make later bundles and reports clearer.
- **Export bundle** — Export bundles preserve the registered artifacts and manifest metadata together.
- **Enrichment bundle** — Use a seed artifact ID to scope enrichment to one registered item or leave it blank to sweep matching artifacts. The bundle records provider attribution, credential visibility, and explainability hints alongside saved outputs.
- **Runtime sessions** — Runtime sessions track Frida/ART hook sessions associated with the case. Shows session ID, target app, start time, and current status for each session.
- **Chain of custody** — Generates a formal chain-of-custody report documenting all evidence handling. Use JSON for machine processing or text/markdown for human review.
- **Integrity report** — Verifies integrity of case artifacts by comparing current hashes with manifest records. Reports any tampering, corruption, or unauthorized modifications to evidence.

---

## Diagnostics

**id** `core` · **10 actions** · **status** functional · **requires** base install + Rust extension

Verify environment readiness, dependency health, device connectivity, and capability maturity before running deeper workflows.

> Use these diagnostics to keep the TUI truthful about environment readiness before deeper investigation work.

**Operator notes**

- Run Core health or Dependency doctor whenever a workstation or virtual environment changes.
- Use List devices, Device info, and Connect to manage ADB connectivity before forensic work.
- Feature matrix keeps the TUI honest about which workflows are stable, gated, or environment-sensitive.

| Action | id | What it does |
|---|---|---|
| Core health | `core.health` | Run the baseline environment checks the TUI depends on before deeper operator workflows. |
| Dependency doctor | `core.doctor` | Inspect optional dependencies, API-key readiness, and install hints without leaving the TUI. |
| Feature matrix | `core.features` | Review the current feature matrix so the TUI shows which workflows are stable, best-effort, or dependency-gated. |
| List devices | `device.list` | List all connected ADB devices with their serial numbers, states, and model information. |
| Device info | `device.info` | Retrieve detailed device properties and getprop values for a specific device by serial. |
| Connect to device | `device.connect` | Connect to a remote device via host:port (e.g., 192.0.2.1:5555) for wireless debugging. |
| Execute shell command | `device.shell` | Execute a shell command on the device and return the output. Useful for device inspection and debugging. |
| Capture screenshot | `device.screenshot` | Capture the device screen as a PNG, filing it under the active case's evidence when one is open. |
| Dump logcat | `device.logcat` | Dump the most recent logcat lines to a file, filing it under the active case's logs when one is open. |
| Reboot device | `device.reboot` | Reboot the device into a chosen mode. The connection drops as soon as the device reboots. |

**Action notes**

- **Core health** — Use this before blaming a workflow failure on evidence or target behavior. The result highlights baseline configuration, ADB visibility, and Rust-extension readiness.
- **Dependency doctor** — This is the fastest TUI path for figuring out which extras, binaries, or secrets are still missing. Hints point to the exact uv sync extra or credential that unlocks a gated workflow.
- **Feature matrix** — Read this before promising replacement-level coverage to an operator or stakeholder. Use the matrix to separate production-ready workflows from best-effort or dependency-gated ones.
- **List devices** — Run this before any device-specific workflow to confirm the target is visible and authorized. The serial shown here is used in most other device actions that require a serial parameter.
- **Device info** — Provide the device serial from the list output to get detailed properties. Useful for verifying Android version, build fingerprint, and device capabilities before forensic work.
- **Connect to device** — Connect to a device over the network using host:port format (e.g., 192.0.2.1:5555). The device must have ADB over WiFi enabled (usually via USB debugging + 'adb tcpip 5555').
- **Execute shell command** — Execute arbitrary shell commands on the device for inspection or debugging. Requires an authorized device serial. Commands run with shell user privileges (not root unless su is available). Output is truncated after large responses; use specific grep patterns for large file listings.
- **Capture screenshot** — The PNG is written on the device and pulled through adb, so it survives transports that corrupt binary shell output. Leave Save PNG to empty to file the capture under the active case's evidence directory instead.
- **Dump logcat** — Lines selects how much of the recent buffer is dumped; the buffer itself is not cleared. Leave Save logcat to empty to file the dump under the active case's logs directory instead.
- **Reboot device** — Reboot returns to the running system; bootloader, recovery, sideload, and download leave the device in that mode. The device drops off adb immediately, so a dispatched reboot is not proof the device came back up.

---

## AI

**id** `ai` · **4 actions** · **status** dependency-gated · **requires** dfs[ml]

Apply lightweight anomaly scoring and password-prediction helpers to structured inputs.

> AI helpers are optional triage accelerators, not authoritative findings.

**Operator notes**

- AI helpers work best on structured JSON emitted by earlier extraction or analysis steps.
- Case-aware outputs keep scored rows and generated candidates attached to the investigation timeline.

| Action | id | What it does |
|---|---|---|
| Anomaly score | `ai.anomaly_score` | Score structured rows for anomalies using selected feature keys. |
| Train malware classifier | `ai.train_malware` | _(no description in the action catalogue)_ |
| Classify malware | `ai.classify_malware` | _(no description in the action catalogue)_ |
| Password predictor | `ai.predict_passwords` | Generate likely password candidates from a training wordlist with optional device-personalization hints. |

**Action notes**

- **Train malware classifier** — Train a machine learning classifier on labeled feature data for malware detection.
- **Classify malware** — Classify unknown samples using a previously trained malware classifier model.

---

## Crypto Wallet

**id** `crypto` · **2 actions** · **status** functional · **requires** local wallet DB

Extract wallet artifacts and inspect blockchain transaction history from recovered data.

> Useful wallet parsing exists now, but coverage is narrower than specialized crypto-forensics suites.

**Operator notes**

- Wallet extraction is case-aware and produces structured outputs that can feed later reporting.
- Transaction lookup is a follow-on enrichment step once you have candidate addresses.

| Action | id | What it does |
|---|---|---|
| Wallet extraction | `crypto.wallets` | Extract wallet-related addresses from a SQLite database and optionally enrich them. |
| Wallet transactions | `crypto.transactions` | _(no description in the action catalogue)_ |

**Action notes**

- **Wallet extraction** — Disable enrichment when you only want extracted addresses without lookup metadata. Case directory stores the wallet extraction output as a derived artifact.

---

## Analysis

**id** `analyze` · **1 actions** · **status** functional · **requires** base install

Run composite evidence analysis with ALEAPP-style parsing, IOC detection, and pattern scanning.

> Composite analysis combines ALEAPP parsing, IOC detection, and pattern scanning in a single workflow.

**Operator notes**

- Use this for initial triage of extracted device data by combining artifact parsing and IOC detection.
- Case directory keeps analysis results tied to the evidence they came from.

| Action | id | What it does |
|---|---|---|
| Analyze evidence directory | `analyze.evidence` | _(no description in the action catalogue)_ |

**Action notes**

- **Analyze evidence directory** — Composite analysis of an evidence directory using ALEAPP-style artifact parsing. Detects IOCs across all parsed records and scans DEX files for malware patterns. Useful for initial triage of extracted device data or forensic images.

---

## Plugins

**id** `plugins` · **1 actions** · **status** functional · **requires** base install

Inspect and manage externally discovered dfs plugins.

> Plugin discovery works via entry points and environment module scanning.

**Operator notes**

- Use Reload to re-discover plugins after installing new packages.
- JSON format is useful for automated plugin inventory processing.

| Action | id | What it does |
|---|---|---|
| List plugins | `plugins.list` | _(no description in the action catalogue)_ |

**Action notes**

- **List plugins** — Lists all discovered dfs plugins from entry points and environment modules. Shows plugin name, version, source, available commands, and health check status. Use JSON format for programmatic processing or text format for human review.

---

## Exploitation

**id** `exploit` · **21 actions**

Assess and exercise offensive research workflows across ADB-TCP, Wi-Fi, Bluetooth, hotspot, USB, and zero-click vectors.

**Operator notes**

- These workflows are research-oriented and may target live services, so confirm scope before execution.
- Use dry-run or validation-style actions first when you need to understand reachability before attempting deeper exploitation steps.

| Action | id | What it does |
|---|---|---|
| Scan ADB-TCP | `exploit.scan.adb_tcp` | _(no description in the action catalogue)_ |
| Scan WiFi | `exploit.scan.wifi` | _(no description in the action catalogue)_ |
| Scan Bluetooth | `exploit.scan.bluetooth` | _(no description in the action catalogue)_ |
| Scan Hotspot | `exploit.scan.hotspot` | _(no description in the action catalogue)_ |
| Scan USB | `exploit.scan.usb` | _(no description in the action catalogue)_ |
| Scan Zero-Click | `exploit.scan.zeroclick` | _(no description in the action catalogue)_ |
| List Targets | `exploit.list_targets` | _(no description in the action catalogue)_ |
| Target Info | `exploit.target.info` | _(no description in the action catalogue)_ |
| Run ADB-TCP Exploit | `exploit.run.adb_tcp` | _(no description in the action catalogue)_ |
| Run WiFi Exploit | `exploit.run.wifi` | _(no description in the action catalogue)_ |
| Run Bluetooth Exploit | `exploit.run.bluetooth` | _(no description in the action catalogue)_ |
| Run Hotspot Exploit | `exploit.run.hotspot` | _(no description in the action catalogue)_ |
| Run Zero-Click Exploit | `exploit.run.zeroclick` | _(no description in the action catalogue)_ |
| Run USB Exploit | `exploit.run.usb` | _(no description in the action catalogue)_ |
| Validate CVE | `exploit.validate.cve` | _(no description in the action catalogue)_ |
| Execute Exploit Chain | `exploit.chain.execute` | _(no description in the action catalogue)_ |
| Validate Exploit Chain | `exploit.chain.validate` | _(no description in the action catalogue)_ |
| Exploit Status | `exploit.status` | _(no description in the action catalogue)_ |
| Exploit Results | `exploit.results` | _(no description in the action catalogue)_ |
| List Evidence | `exploit.evidence.list` | _(no description in the action catalogue)_ |
| View Evidence | `exploit.evidence.view` | _(no description in the action catalogue)_ |

---
