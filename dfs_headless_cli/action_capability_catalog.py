"""Per-action capability claims shared by every surface (generated).

The single source is ``dfs-tui/src/app/catalog/action_capabilities.rs``, which
the Rust TUI renders and ``docs/MODULES_REFERENCE.md`` documents. This module
is the Python projection of that table, so the desktop GUI and the registry
cannot claim a different maturity for the same action.

Do not hand-edit: regenerate with ``python scripts/gen_capability_catalog.py``;
CI runs ``--check``.
"""

from __future__ import annotations

from typing import Final

CAPABILITY_STATUSES: Final[tuple[str, ...]] = (
    "best-effort",
    "dependency-gated",
    "functional",
    "production-ready",
)

ACTION_CAPABILITIES: Final[dict[str, dict[str, str]]] = {
    "ai.anomaly_score": {
        "status": "dependency-gated",
        "requirements": "dfs[ml]",
        "notes": "These workflows are assistive triage helpers rather than authoritative conclusions.",
    },
    "ai.classify_malware": {
        "status": "dependency-gated",
        "requirements": "dfs[ml]",
        "notes": "Classification using a previously trained model. Requires the same ml extras.",
    },
    "ai.predict_passwords": {
        "status": "dependency-gated",
        "requirements": "dfs[ml]",
        "notes": "These workflows are assistive triage helpers rather than authoritative conclusions.",
    },
    "ai.train_malware": {
        "status": "dependency-gated",
        "requirements": "dfs[ml]",
        "notes": "ML classifier training on labeled feature data. Requires scikit-learn via the ml extra.",
    },
    "analyze.evidence": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Composite analysis combining artifact parsing, IOC detection, and DEX pattern scanning.",
    },
    "apk.analyze": {
        "status": "dependency-gated",
        "requirements": "dfs[apk]",
        "notes": "Static APK triage is now materially stronger with components, signing, code signals, and transparent risk scoring, but it still sits below full replacement parity for dedicated APK suites.",
    },
    "apk.decompile": {
        "status": "best-effort",
        "requirements": "dfs[apk]",
        "notes": "Structured unpack/apktool/jadx stage reporting now exists, but deeper source-recovery ergonomics still depend on external tooling.",
    },
    "apk.dex": {
        "status": "functional",
        "requirements": "Rust extension",
        "notes": "Rust-powered DEX header parsing works on both standalone DEX files and APK archives.",
    },
    "apk.permissions": {
        "status": "dependency-gated",
        "requirements": "dfs[apk]",
        "notes": "Static APK triage is now materially stronger with components, signing, code signals, and transparent risk scoring, but it still sits below full replacement parity for dedicated APK suites.",
    },
    "apk.scan": {
        "status": "functional",
        "requirements": "Rust extension; optional yara fallback",
        "notes": "Local scanning is available today even when optional Python YARA support is absent.",
    },
    "apk.vulnerability": {
        "status": "dependency-gated",
        "requirements": "dfs[apk]",
        "notes": "Static APK triage is now materially stronger with components, signing, code signals, and transparent risk scoring, but it still sits below full replacement parity for dedicated APK suites.",
    },
    "case.artifact": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.artifacts": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.chain_of_custody": {
        "status": "functional",
        "requirements": "base install + case workspace",
        "notes": "Case-aware chain-of-custody derived from the managed artifact manifest.",
    },
    "case.enrich": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.export": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.graph": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.init": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.integrity": {
        "status": "functional",
        "requirements": "base install + case workspace",
        "notes": "Verifies artifact hashes against the case manifest to detect tampering or drift.",
    },
    "case.lineage": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.register": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "case.runtime_sessions": {
        "status": "functional",
        "requirements": "base install + case workspace",
        "notes": "Lists Frida/runtime sessions tracked within a case workspace.",
    },
    "case.summary": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Case workspace and artifact-manifest flows are live, though resumable execution still needs another pass.",
    },
    "core.doctor": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Dependency doctor exposes optional extras, missing binaries, and missing secrets with remediation hints.",
    },
    "core.features": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Use the feature matrix to verify maturity claims before relying on a workflow in the TUI.",
    },
    "core.health": {
        "status": "functional",
        "requirements": "base install + Rust extension",
        "notes": "Baseline config, ADB, and native-extension checks should pass before treating later failures as workflow issues.",
    },
    "credentials.gesture": {
        "status": "best-effort",
        "requirements": "adb + device access",
        "notes": "Results depend on Android version, OEM paths, privilege level, and target state.",
    },
    "credentials.keystore": {
        "status": "best-effort",
        "requirements": "adb + device access",
        "notes": "Results depend on Android version, OEM paths, privilege level, and target state.",
    },
    "credentials.offline_password": {
        "status": "production-ready",
        "requirements": "Rust extension + wordlist",
        "notes": "Rust-accelerated dictionary attack. Runs entirely offline against a password hash.",
    },
    "credentials.offline_password_rules": {
        "status": "functional",
        "requirements": "base install + wordlist",
        "notes": "Rule-based password mutation with suffix generation. Broader coverage than plain dictionary.",
    },
    "credentials.offline_pin": {
        "status": "production-ready",
        "requirements": "Rust extension",
        "notes": "High-speed offline PIN brute-force powered by the Rust native core. No device needed.",
    },
    "credentials.pin": {
        "status": "best-effort",
        "requirements": "adb + device access",
        "notes": "Results depend on Android version, OEM paths, privilege level, and target state.",
    },
    "credentials.wifi": {
        "status": "best-effort",
        "requirements": "adb + device access",
        "notes": "Results depend on Android version, OEM paths, privilege level, and target state.",
    },
    "crypto.transactions": {
        "status": "functional",
        "requirements": "local wallet DB or address input",
        "notes": "Current support is practical, but not as deep as specialized crypto-investigation suites.",
    },
    "crypto.wallets": {
        "status": "functional",
        "requirements": "local wallet DB or address input",
        "notes": "Current support is practical, but not as deep as specialized crypto-investigation suites.",
    },
    "device.connect": {
        "status": "functional",
        "requirements": "adb",
        "notes": "Device management requires adb binaries in PATH or dfs[adb] extras. Connection and shell actions may require device authorization.",
    },
    "device.info": {
        "status": "functional",
        "requirements": "adb",
        "notes": "Device management requires adb binaries in PATH or dfs[adb] extras. Connection and shell actions may require device authorization.",
    },
    "device.list": {
        "status": "functional",
        "requirements": "adb",
        "notes": "Device management requires adb binaries in PATH or dfs[adb] extras. Connection and shell actions may require device authorization.",
    },
    "device.logcat": {
        "status": "functional",
        "requirements": "adb + authorized device",
        "notes": "Capture and reboot run over adb shell. A screenshot can come back empty on a secured lock screen, and a reboot drops the connection before it can be confirmed, so a successful dispatch is not proof the device stayed up.",
    },
    "device.reboot": {
        "status": "functional",
        "requirements": "adb + authorized device",
        "notes": "Capture and reboot run over adb shell. A screenshot can come back empty on a secured lock screen, and a reboot drops the connection before it can be confirmed, so a successful dispatch is not proof the device stayed up.",
    },
    "device.screenshot": {
        "status": "functional",
        "requirements": "adb + authorized device",
        "notes": "Capture and reboot run over adb shell. A screenshot can come back empty on a secured lock screen, and a reboot drops the connection before it can be confirmed, so a successful dispatch is not proof the device stayed up.",
    },
    "device.shell": {
        "status": "functional",
        "requirements": "adb",
        "notes": "Device management requires adb binaries in PATH or dfs[adb] extras. Connection and shell actions may require device authorization.",
    },
    "extraction.all": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Bulk extraction across all primary categories. Individual failures don't block the overall run.",
    },
    "extraction.browser": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "extraction.call_logs": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "extraction.contacts": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "extraction.location": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "extraction.media": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "extraction.messaging": {
        "status": "best-effort",
        "requirements": "adb + app access",
        "notes": "Coverage varies by app, encryption scheme, and artifact location.",
    },
    "extraction.sms": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Broad coverage exists today, but some outputs remain device- and app-specific.",
    },
    "forensics.correlate": {
        "status": "production-ready",
        "requirements": "local files",
        "notes": "These offline investigation flows are among the most stable capabilities in dfs today, especially in case-aware file-based workflows.",
    },
    "forensics.parse": {
        "status": "production-ready",
        "requirements": "local files",
        "notes": "These offline investigation flows are among the most stable capabilities in dfs today, especially in case-aware file-based workflows.",
    },
    "forensics.recover": {
        "status": "best-effort",
        "requirements": "adb + device/root for deeper coverage",
        "notes": "These paths are long-running and more sensitive to privileges, scale, and device behavior.",
    },
    "forensics.snapshot": {
        "status": "best-effort",
        "requirements": "adb + device/root for deeper coverage",
        "notes": "These paths are long-running and more sensitive to privileges, scale, and device behavior.",
    },
    "forensics.sqlite": {
        "status": "production-ready",
        "requirements": "local files",
        "notes": "These offline investigation flows are among the most stable capabilities in dfs today, especially in case-aware file-based workflows.",
    },
    "forensics.timeline": {
        "status": "production-ready",
        "requirements": "local files",
        "notes": "These offline investigation flows are among the most stable capabilities in dfs today, especially in case-aware file-based workflows.",
    },
    "intelligence.cve": {
        "status": "functional",
        "requirements": "some commands also need threat-intel extras",
        "notes": "Coverage is broad, but certain feeds and queries still depend on external services or extras.",
    },
    "intelligence.ioc": {
        "status": "functional",
        "requirements": "some commands also need threat-intel extras",
        "notes": "Coverage is broad, but certain feeds and queries still depend on external services or extras.",
    },
    "intelligence.otx": {
        "status": "dependency-gated",
        "requirements": "dfs[threat-intel] + API keys",
        "notes": "External-intelligence lookups need both the package extras and configured service credentials.",
    },
    "intelligence.stix": {
        "status": "functional",
        "requirements": "some commands also need threat-intel extras",
        "notes": "Coverage is broad, but certain feeds and queries still depend on external services or extras.",
    },
    "intelligence.taxii": {
        "status": "functional",
        "requirements": "some commands also need threat-intel extras",
        "notes": "Coverage is broad, but certain feeds and queries still depend on external services or extras.",
    },
    "intelligence.virustotal": {
        "status": "dependency-gated",
        "requirements": "dfs[threat-intel] + API keys",
        "notes": "External-intelligence lookups need both the package extras and configured service credentials.",
    },
    "network.api_discovery": {
        "status": "dependency-gated",
        "requirements": "dfs[network]",
        "notes": "These workflows are useful once the network extras are installed, but they are not available on a base install.",
    },
    "network.capture": {
        "status": "best-effort",
        "requirements": "dfs[network] + root + tcpdump",
        "notes": "Device capture depends heavily on device privileges, shell tooling, and traffic visibility.",
    },
    "network.summarize": {
        "status": "dependency-gated",
        "requirements": "dfs[network]",
        "notes": "These workflows are useful once the network extras are installed, but they are not available on a base install.",
    },
    "plugins.list": {
        "status": "functional",
        "requirements": "base install",
        "notes": "Discovers plugins from entry points and environment modules.",
    },
    "report.chain_of_custody": {
        "status": "functional",
        "requirements": "base install; integrity requires a managed case workspace",
        "notes": "These reporting support flows are case-manifest aware and help operators package evidence with clearer provenance and drift signals.",
    },
    "report.generate": {
        "status": "functional",
        "requirements": "base install; PDF also needs weasyprint or xhtml2pdf",
        "notes": "Case-aware reporting now folds in workspace inventory, integrity verification, and evidence summaries; PDF output remains dependency-gated.",
    },
    "report.integrity": {
        "status": "functional",
        "requirements": "base install; integrity requires a managed case workspace",
        "notes": "These reporting support flows are case-manifest aware and help operators package evidence with clearer provenance and drift signals.",
    },
    "runtime.bypass_root": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.bypass_ssl": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.heap_dump": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.hook": {
        "status": "dependency-gated",
        "requirements": "dfs[frida] + Frida server",
        "notes": "Managed hook sessions save scripts, logs, and reconnect state when Case directory is set.",
    },
    "runtime.memory_search": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.preflight": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.session": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.session_reconnect": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.session_reload": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.session_stop": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.sessions": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "runtime.trace": {
        "status": "best-effort",
        "requirements": "dfs[frida] + compatible target",
        "notes": "These workflows are highly target- and environment-dependent even after runtime extras are installed and preflight passes.",
    },
    "security.app_sweep": {
        "status": "functional",
        "requirements": "adb + device access; pulls each app APK",
        "notes": "Static and live assessment run per app. A full device sweep is slow, so store-installed apps are skipped unless explicitly requested, and an app whose APK the host antivirus blocks is ranked in its own tier.",
    },
    "security.attack_surface": {
        "status": "functional",
        "requirements": "APK analysis JSON or APK path; adb optional for live probes",
        "notes": "Static assessment works offline, while safe package-manager probes enrich exported component, provider, and deep-link reachability when a device and package are available.",
    },
    "security.audit": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
    "security.bootloader": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
    "security.hardware": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
    "security.malware": {
        "status": "functional",
        "requirements": "Rust extension; optional yara fallback",
        "notes": "Pattern-based malware scanning is available locally even without optional yara-python.",
    },
    "security.network_scan": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
    "security.owasp": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
    "security.selinux": {
        "status": "functional",
        "requirements": "adb + device access",
        "notes": "Security findings are generally available today, but artifact quality and device privilege still shape how much evidence the workflow can surface.",
    },
}
