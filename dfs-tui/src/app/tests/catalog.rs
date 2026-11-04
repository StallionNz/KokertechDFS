use super::*;

#[test]
fn default_modules_include_case_management_actions() {
    let modules = default_modules();
    let case_module = modules
        .iter()
        .find(|module| module.id == "case")
        .expect("case module should be present");

    let action_ids: Vec<&str> = case_module
        .actions
        .iter()
        .map(|action| action.id.as_str())
        .collect();
    assert!(action_ids.contains(&"case.init"));
    assert!(action_ids.contains(&"case.summary"));
    assert!(action_ids.contains(&"case.graph"));
    assert!(action_ids.contains(&"case.artifacts"));
    assert!(action_ids.contains(&"case.artifact"));
    assert!(action_ids.contains(&"case.lineage"));
    assert!(action_ids.contains(&"case.export"));
    assert!(action_ids.contains(&"case.enrich"));
    assert!(action_ids.contains(&"case.register"));
}

#[test]
fn default_modules_include_diagnostics_actions() {
    let modules = default_modules();
    let diagnostics = modules
        .iter()
        .find(|module| module.id == "core")
        .expect("diagnostics module should be present");

    let action_ids: Vec<&str> = diagnostics
        .actions
        .iter()
        .map(|action| action.id.as_str())
        .collect();
    assert!(action_ids.contains(&"core.health"));
    assert!(action_ids.contains(&"core.doctor"));
    assert!(action_ids.contains(&"core.features"));
}

#[test]
fn device_quick_actions_are_catalogued_with_their_own_fields() {
    let modules = default_modules();
    let action = |id: &str| {
        modules
            .iter()
            .flat_map(|module| module.actions.iter())
            .find(|action| action.id == id)
            .unwrap_or_else(|| panic!("{id} should be in the catalogue"))
    };
    let keys = |id: &str| -> Vec<String> {
        action(id)
            .fields
            .iter()
            .map(|field| field.key.clone())
            .collect()
    };

    // The device panel dispatched these three before the catalogue knew them.
    for id in ["device.screenshot", "device.logcat", "device.reboot"] {
        assert!(
            action(id).capability_metadata().is_some(),
            "{id} should carry a capability claim"
        );
    }

    let screenshot = keys("device.screenshot");
    for key in ["serial", "case_dir", "output_path"] {
        assert!(
            screenshot.contains(&key.to_string()),
            "screenshot should expose {key}"
        );
    }

    let logcat = keys("device.logcat");
    for key in ["serial", "case_dir", "lines", "output_path"] {
        assert!(
            logcat.contains(&key.to_string()),
            "logcat should expose {key}"
        );
    }

    let reboot = action("device.reboot");
    assert_eq!(keys("device.reboot"), vec!["serial", "target"]);
    let target = reboot
        .fields
        .iter()
        .find(|field| field.key == "target")
        .expect("reboot target field should exist");
    assert_eq!(target.value, "system");
    assert_eq!(
        target.options.len(),
        5,
        "every reboot mode should be offered"
    );
    assert!(reboot.confirm, "a reboot must be confirmed before dispatch");
    assert!(!action("device.logcat").confirm);
}

#[test]
fn default_modules_expose_module_descriptions_and_help_text() {
    let modules = default_modules();

    for module in &modules {
        assert!(
            module.description().is_some(),
            "module {} should have a description",
            module.id
        );
        assert!(
            !module.help_lines().is_empty(),
            "module {} should have help text",
            module.id
        );
    }

    let runtime = modules
        .iter()
        .find(|module| module.id == "runtime")
        .expect("runtime module should exist");
    assert_eq!(runtime.device_action_count(), 0);
    assert_eq!(runtime.case_aware_action_count(), 12);
    assert_eq!(runtime.output_action_count(), 7);
}

#[test]
fn default_modules_expose_case_dir_for_case_aware_actions() {
    let modules = default_modules();
    let expected_actions = [
        "extraction.sms",
        "extraction.contacts",
        "extraction.call_logs",
        "extraction.browser",
        "extraction.messaging",
        "extraction.media",
        "extraction.location",
        "forensics.snapshot",
        "forensics.sqlite",
        "forensics.timeline",
        "forensics.import_aleapp",
        "forensics.decode_protobuf",
        "forensics.correlate",
        "forensics.recover",
        "apk.permissions",
        "apk.analyze",
        "apk.decompile",
        "apk.vulnerability",
        "apk.scan",
        "runtime.hook",
        "runtime.bypass_ssl",
        "runtime.bypass_root",
        "runtime.trace",
        "runtime.sessions",
        "runtime.session",
        "runtime.session_reload",
        "runtime.session_reconnect",
        "runtime.session_stop",
        "runtime.memory_search",
        "runtime.heap_dump",
        "intelligence.ioc",
        "intelligence.cve",
        "intelligence.cve_risk",
        "intelligence.virustotal",
        "intelligence.otx",
        "intelligence.stix",
        "intelligence.taxii",
        "ai.anomaly_score",
        "ai.predict_passwords",
        "crypto.wallets",
        "case.enrich",
        "report.generate",
        "report.chain_of_custody",
        "report.integrity",
        "credentials.pin",
        "credentials.gesture",
        "credentials.wifi",
        "credentials.keystore",
        "credentials.passkeys",
        "network.capture",
        "network.summarize",
        "network.api_discovery",
        "security.audit",
        "security.selinux",
        "security.malware",
        "security.network_scan",
        "security.bootloader",
        "security.hardware",
        "security.attack_surface",
        "security.app_sweep",
        "security.owasp",
    ];

    for action_id in expected_actions {
        let action = modules
            .iter()
            .flat_map(|module| module.actions.iter())
            .find(|action| action.id == action_id)
            .unwrap_or_else(|| panic!("missing action {action_id}"));

        assert!(
            action.fields.iter().any(|field| field.key == "case_dir"),
            "action {action_id} should expose a case_dir field"
        );
    }
}

#[test]
fn key_case_aware_actions_expose_descriptions_and_help_text() {
    let modules = default_modules();
    let expected_actions = [
        "case.init",
        "extraction.sms",
        "forensics.snapshot",
        "forensics.import_aleapp",
        "report.generate",
        "report.chain_of_custody",
        "report.integrity",
        "network.capture",
        "apk.analyze",
        "runtime.hook",
        "runtime.heap_dump",
        "security.attack_surface",
        "security.app_sweep",
        "security.audit",
        "ai.anomaly_score",
        "case.enrich",
        "crypto.wallets",
        "credentials.passkeys",
    ];

    for action_id in expected_actions {
        let action = modules
            .iter()
            .flat_map(|module| module.actions.iter())
            .find(|action| action.id == action_id)
            .unwrap_or_else(|| panic!("action {action_id} should exist"));

        assert!(
            action.description().is_some(),
            "action {action_id} should have a description"
        );
        assert!(
            !action.help_lines().is_empty(),
            "action {action_id} should have help text"
        );
    }
}

#[test]
fn app_sweep_action_exposes_selection_and_ranking_fields() {
    let modules = default_modules();
    let action = modules
        .iter()
        .flat_map(|module| module.actions.iter())
        .find(|action| action.id == "security.app_sweep")
        .expect("security.app_sweep should exist");

    assert_eq!(action.label, "Installed app sweep");
    assert!(action.requires_device, "a sweep always needs a device");
    assert!(action.is_case_aware());
    assert!(action.has_output_field());

    let keys: Vec<&str> = action
        .fields
        .iter()
        .map(|field| field.key.as_str())
        .collect();
    for key in [
        "packages",
        "installers",
        "include_store_installed",
        "limit",
        "output",
        "case_dir",
    ] {
        assert!(
            keys.contains(&key),
            "security.app_sweep should expose {key}"
        );
    }
    assert!(
        !keys.contains(&"serial"),
        "the device serial is injected from the selected device, not typed"
    );

    let include_store = action
        .fields
        .iter()
        .find(|field| field.key == "include_store_installed")
        .expect("include_store_installed field should exist");
    assert_eq!(include_store.value, "false");

    let metadata = action
        .capability_metadata()
        .expect("security.app_sweep should expose capability metadata");
    assert_eq!(metadata.status, "functional");
}

#[test]
fn modules_and_actions_expose_truth_alignment_metadata() {
    let modules = default_modules();
    let runtime = modules
        .iter()
        .find(|module| module.id == "runtime")
        .expect("runtime module should exist");
    let runtime_meta = runtime
        .capability_metadata()
        .expect("runtime module should expose capability metadata");
    assert_eq!(runtime_meta.status, "dependency-gated");
    assert!(runtime_meta.requirements.contains("Frida"));

    let doctor = modules
        .iter()
        .flat_map(|module| module.actions.iter())
        .find(|action| action.id == "core.doctor")
        .expect("core.doctor should exist");
    let doctor_meta = doctor
        .capability_metadata()
        .expect("core.doctor should expose capability metadata");
    assert_eq!(doctor_meta.status, "functional");
    assert!(doctor_meta.notes.contains("remediation hints"));

    let report = modules
        .iter()
        .flat_map(|module| module.actions.iter())
        .find(|action| action.id == "report.generate")
        .expect("report.generate should exist");
    let report_meta = report
        .capability_metadata()
        .expect("report.generate should expose capability metadata");
    assert_eq!(report_meta.status, "functional");
    assert!(report_meta.notes.contains("PDF"));

    let integrity = modules
        .iter()
        .flat_map(|module| module.actions.iter())
        .find(|action| action.id == "report.integrity")
        .expect("report.integrity should exist");
    let integrity_meta = integrity
        .capability_metadata()
        .expect("report.integrity should expose capability metadata");
    assert_eq!(integrity_meta.status, "functional");
    assert!(integrity_meta.notes.contains("case-manifest"));
}
