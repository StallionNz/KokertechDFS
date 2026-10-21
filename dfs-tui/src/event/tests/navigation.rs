// Navigation matrix for the main TUI, exercised through handle_event (the real
// event-loop entry point) so overlay preservation is part of every check.
// Focus: arrow keys must move exactly one position per press after the
// sequential-navigation fix, and overlays must never leak keys into the
// underlying panel selection.

use super::*;
use crate::app::DeviceItem;

fn key(code: KeyCode) -> Event {
    Event::Key(KeyEvent::new(code, KeyModifiers::NONE))
}

fn key_mod(code: KeyCode, modifiers: KeyModifiers) -> Event {
    Event::Key(KeyEvent::new(code, modifiers))
}

/// The key-up half of a physical key press.  Windows delivers one of these
/// after every ``Press``; Unix reports ``Press`` only unless the terminal
/// enables the kitty keyboard protocol.
fn release(code: KeyCode) -> Event {
    Event::Key(KeyEvent::new_with_kind(
        code,
        KeyModifiers::NONE,
        KeyEventKind::Release,
    ))
}

fn sample_devices(count: usize) -> Vec<DeviceItem> {
    (0..count)
        .map(|i| DeviceItem {
            serial: format!("emulator-555{}", i),
            adb_state: "device".to_string(),
            state: "device".to_string(),
            model: Some(format!("Pixel {}", i)),
            device: None,
            transport_id: None,
        })
        .collect()
}

fn catalog_app() -> App {
    // Deterministic 4-module catalog: Alpha(3 actions), Beta, Gamma, Delta.
    let json = r#"{
        "modules": [
            {"id": "m1", "label": "Alpha", "actions": [
                {"id": "a1", "label": "One"},
                {"id": "a2", "label": "Two"},
                {"id": "a3", "label": "Three"}
            ]},
            {"id": "m2", "label": "Beta", "actions": [{"id": "b1", "label": "One"}]},
            {"id": "m3", "label": "Gamma", "actions": [{"id": "g1", "label": "One"}]},
            {"id": "m4", "label": "Delta", "actions": [{"id": "d1", "label": "One"}]}
        ]
    }"#;
    let callback = none_callback();
    App::from_loaded_config_and_catalog(callback, None, Some(json))
}

#[test]
fn arrows_navigate_modules_sequentially() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;
    assert_eq!(app.selected_module, 0);

    for expected in [1, 2] {
        assert!(!handle_event(&mut app, key(KeyCode::Down)));
        assert_eq!(app.selected_module, expected);
    }
    for expected in [1, 0] {
        assert!(!handle_event(&mut app, key(KeyCode::Up)));
        assert_eq!(app.selected_module, expected);
    }
    assert!(matches!(app.overlay, Overlay::None));
}

#[test]
fn left_right_are_sequential_and_bounded() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;
    app.selected_module = 0;

    assert!(!handle_event(&mut app, key(KeyCode::Right)));
    assert_eq!(app.selected_module, 1, "Right moves one position forward");
    assert!(!handle_event(&mut app, key(KeyCode::Right)));
    assert_eq!(
        app.selected_module, 2,
        "Right must not wrap into the next row"
    );

    assert!(!handle_event(&mut app, key(KeyCode::Left)));
    assert_eq!(app.selected_module, 1, "Left moves one position back");
    assert!(!handle_event(&mut app, key(KeyCode::Left)));
    assert_eq!(app.selected_module, 0);

    // Both are clamped at the list boundaries.
    assert!(!handle_event(&mut app, key(KeyCode::Left)));
    assert_eq!(app.selected_module, 0);
    app.selected_module = app.modules.len() - 1;
    assert!(!handle_event(&mut app, key(KeyCode::Right)));
    assert_eq!(app.selected_module, app.modules.len() - 1);
}

#[test]
fn key_release_events_never_move_the_selection() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;
    app.selected_module = 0;

    assert!(!handle_event(&mut app, release(KeyCode::Down)));
    assert_eq!(
        app.selected_module, 0,
        "a key release must not move the selection"
    );

    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.selected_module, 1, "one press moves exactly one row");

    assert!(!handle_event(&mut app, release(KeyCode::Down)));
    assert_eq!(
        app.selected_module, 1,
        "the release that follows a press must not move again"
    );

    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert!(!handle_event(&mut app, release(KeyCode::Up)));
    assert_eq!(app.selected_module, 0);
}

#[test]
fn action_menu_steps_one_action_per_press() {
    let mut app = catalog_app();
    app.active_panel = Panel::Modules;
    app.selected_module = 0; // Alpha: One, Two, Three.

    assert!(!handle_event(&mut app, key(KeyCode::Enter)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu, got {:?}", app.overlay);
    };
    assert_eq!(state.action_index, 0);

    // The second action must stay reachable: one press, plus the Windows
    // key-up event the press is always followed by.
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert!(!handle_event(&mut app, release(KeyCode::Down)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu to stay open, got {:?}", app.overlay);
    };
    assert_eq!(state.action_index, 1, "one press selects the next action");

    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert!(!handle_event(&mut app, release(KeyCode::Down)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu to stay open, got {:?}", app.overlay);
    };
    assert_eq!(state.action_index, 2);

    // Up is the mirror image and still bounded at the first action.
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert!(!handle_event(&mut app, release(KeyCode::Up)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu to stay open, got {:?}", app.overlay);
    };
    assert_eq!(state.action_index, 1);
}

#[test]
fn arrows_stop_at_module_list_boundaries() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;

    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_module, 0);

    app.selected_module = app.modules.len() - 1;
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.selected_module, app.modules.len() - 1);
}

#[test]
fn devices_arrows_move_one_position_bounded() {
    let mut app = App::new(none_callback());
    app.devices = sample_devices(3);
    app.active_panel = Panel::Devices;
    app.selected_device = 0;

    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.selected_device, 1);
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.selected_device, 2);
    // Bounded at the end.
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.selected_device, 2);

    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_device, 1);
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_device, 0);
    // Bounded at the start.
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_device, 0);
}

#[test]
fn output_arrows_scroll_one_position_bounded() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Output;

    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(app.output_scroll, 1);
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.output_scroll, 0);
    // Bounded at zero.
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.output_scroll, 0);
}

#[test]
fn tab_cycles_the_four_visible_panels() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;

    let expected = [Panel::Case, Panel::Output, Panel::Devices, Panel::Modules];
    for panel in expected {
        assert!(!handle_event(&mut app, key(KeyCode::Tab)));
        assert_eq!(app.active_panel, panel);
    }
}

#[test]
fn number_shortcuts_select_module_and_focus_modules_panel() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Devices;

    assert!(!handle_event(&mut app, key(KeyCode::Char('3'))));
    assert_eq!(app.selected_module, 2);
    assert_eq!(app.active_panel, Panel::Modules);

    // '0' has no module shortcut and must be a no-op.
    let before = app.selected_module;
    assert!(!handle_event(&mut app, key(KeyCode::Char('0'))));
    assert_eq!(app.selected_module, before);
}

#[test]
fn arrows_respect_module_search_filter() {
    let mut app = catalog_app();
    // "ta" matches only Beta and Delta.
    app.search = Some(SearchState {
        target: SearchTarget::Modules,
        query: "ta".to_string(),
    });
    app.active_panel = Panel::Modules;
    app.selected_module = 0; // Alpha: not in the filtered set.

    let visible = app.visible_modules();
    assert_eq!(visible, vec![1, 3], "filter must match only Beta and Delta");

    // Down from an out-of-filter selection lands on the first visible module.
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert_eq!(
        app.selected_module, 3,
        "Down moves to the next visible module"
    );

    // Up then steps back within the filtered list.
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_module, 1);
    // ... and is bounded at the filtered start.
    assert!(!handle_event(&mut app, key(KeyCode::Up)));
    assert_eq!(app.selected_module, 1);
}

#[test]
fn overlay_arrows_do_not_leak_into_main_navigation() {
    let mut app = catalog_app();
    app.active_panel = Panel::Modules;
    app.selected_module = 0;

    // Enter opens the action menu for the selected module.
    assert!(!handle_event(&mut app, key(KeyCode::Enter)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu, got {:?}", app.overlay);
    };
    assert_eq!(state.module_index, 0);
    assert_eq!(state.action_index, 0);

    // Down inside the menu moves the action, never the module selection.
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected action menu to stay open, got {:?}", app.overlay);
    };
    assert_eq!(state.action_index, 1);
    assert_eq!(app.selected_module, 0, "module selection must not change");

    // Esc closes the menu back to the main view.
    assert!(!handle_event(&mut app, key(KeyCode::Esc)));
    assert!(matches!(app.overlay, Overlay::None));
}

#[test]
fn help_overlay_swallows_arrows() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;
    app.selected_module = 0;

    assert!(!handle_event(
        &mut app,
        key_mod(KeyCode::Char('?'), KeyModifiers::SHIFT)
    ));
    assert!(matches!(app.overlay, Overlay::Help));

    // Arrows while help is open must not move the underlying selection.
    assert!(!handle_event(&mut app, key(KeyCode::Down)));
    assert!(matches!(app.overlay, Overlay::Help));
    assert_eq!(app.selected_module, 0);

    assert!(!handle_event(&mut app, key(KeyCode::Esc)));
    assert!(matches!(app.overlay, Overlay::None));
}

#[test]
fn ctrl_arrows_resize_top_panel() {
    let mut app = App::new(none_callback());
    assert_eq!(app.top_height, 9);

    assert!(!handle_event(
        &mut app,
        key_mod(KeyCode::Down, KeyModifiers::CONTROL)
    ));
    assert_eq!(app.top_height, 10);

    assert!(!handle_event(
        &mut app,
        key_mod(KeyCode::Up, KeyModifiers::CONTROL)
    ));
    assert_eq!(app.top_height, 9);
}

#[test]
fn page_keys_scroll_module_list() {
    let mut app = App::new(none_callback());
    app.active_panel = Panel::Modules;
    app.module_scroll = 0;

    assert!(!handle_event(&mut app, key(KeyCode::PageDown)));
    assert!(app.module_scroll > 0);

    assert!(!handle_event(&mut app, key(KeyCode::PageUp)));
    assert_eq!(app.module_scroll, 0);
}
