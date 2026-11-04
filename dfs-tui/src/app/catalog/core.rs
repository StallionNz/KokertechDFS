use super::super::ModuleEntry;
use super::fields::{action, case_dir_field, choice_field, module, number_field, text_field};

pub(super) fn build_module() -> ModuleEntry {
    module(
        "core",
        "Diagnostics",
        vec![
            action("core.health", "Core health", vec![], false, false),
            action("core.doctor", "Dependency doctor", vec![], false, false),
            action("core.features", "Feature matrix", vec![], false, false),
            action("device.list", "List devices", vec![], false, false),
            action(
                "device.info",
                "Device info",
                vec![text_field("serial", "Device serial", "")],
                false,
                false,
            ),
            action(
                "device.connect",
                "Connect to device",
                vec![text_field("host", "Host:port", "192.0.2.1:5555")],
                false,
                false,
            ),
            action(
                "device.shell",
                "Execute shell command",
                vec![
                    text_field("serial", "Device serial", ""),
                    text_field("command", "Command", "echo hello"),
                    number_field("timeout", "Timeout (seconds)", "30"),
                ],
                false,
                false,
            ),
            action(
                "device.screenshot",
                "Capture screenshot",
                vec![
                    text_field("serial", "Device serial", ""),
                    case_dir_field(),
                    text_field("output_path", "Save PNG to", ""),
                ],
                false,
                false,
            ),
            action(
                "device.logcat",
                "Dump logcat",
                vec![
                    text_field("serial", "Device serial", ""),
                    case_dir_field(),
                    number_field("lines", "Lines", "500"),
                    text_field("output_path", "Save logcat to", ""),
                ],
                false,
                false,
            ),
            action(
                "device.reboot",
                "Reboot device",
                vec![
                    text_field("serial", "Device serial", ""),
                    choice_field(
                        "target",
                        "Reboot target",
                        "system",
                        &["system", "bootloader", "recovery", "sideload", "download"],
                    ),
                ],
                false,
                true,
            ),
        ],
    )
}
