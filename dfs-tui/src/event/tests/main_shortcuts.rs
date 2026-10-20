use super::*;

#[test]
fn build_search_prompt_reflects_output_target_and_existing_query() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.search = Some(SearchState {
        target: SearchTarget::Output,
        query: "certificate".to_string(),
    });

    let prompt = build_search_prompt(&app, SearchTarget::Output);

    assert_eq!(prompt.title, "Search Output");
    assert_eq!(prompt.fields[0].value, "certificate");
    assert!(prompt
        .description
        .as_deref()
        .unwrap_or_default()
        .contains("output logs"));
    assert!(prompt
        .help_lines
        .iter()
        .any(|line| line.contains("Output panel")));
    assert!(prompt
        .help_lines
        .iter()
        .any(|line| line.contains("empty query to clear the current output filter")));
}

#[test]
fn handle_main_opens_case_summary_prompt_from_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_case_dir = Some("./cases/CASE-123".to_string());

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('o'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::Prompt(prompt) = &app.overlay else {
        panic!("expected prompt overlay");
    };
    let case_dir = prompt
        .fields
        .iter()
        .find(|field| field.key == "case_dir")
        .expect("case_dir field should exist");
    assert_eq!(prompt.title, "Summary");
    assert_eq!(case_dir.value, "./cases/CASE-123");
    assert!(prompt.help_lines[0].contains("Quick case access from the main TUI"));
}

// Regression tests: handle_event must preserve the overlay that the main
// handler opens as a side effect. The Overlay::None arm used to hardcode
// next_overlay = Overlay::None, discarding Help/Prompt/ActionMenu the moment
// they were opened (navigation kept working, everything overlay-based died).

#[test]
fn handle_event_preserves_help_overlay_opened_by_question_key() {
    let callback = none_callback();
    let mut app = App::new(callback);

    let quit = handle_event(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('?'), KeyModifiers::SHIFT)),
    );

    assert!(!quit);
    assert!(
        matches!(app.overlay, Overlay::Help),
        "help overlay opened by '?' must persist across handle_event, got {:?}",
        app.overlay
    );
}

#[test]
fn handle_event_preserves_prompt_overlay_opened_by_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_case_dir = Some("./cases/CASE-123".to_string());

    let quit = handle_event(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('o'), KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert!(
        matches!(app.overlay, Overlay::Prompt(_)),
        "prompt overlay opened by 'o' must persist across handle_event, got {:?}",
        app.overlay
    );
}

#[test]
fn handle_event_preserves_action_menu_overlay_opened_by_enter() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;

    let quit = handle_event(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Enter, KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert!(
        matches!(app.overlay, Overlay::ActionMenu(_)),
        "action menu opened by Enter on Modules must persist across handle_event, got {:?}",
        app.overlay
    );
}

#[test]
fn handle_main_opens_diagnostics_menu_from_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('d'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::ActionMenu(state) = &app.overlay else {
        panic!("expected diagnostics action menu");
    };
    let module = app
        .modules
        .get(state.module_index)
        .expect("diagnostics module should exist");
    let action = module
        .actions
        .get(state.action_index)
        .expect("dependency doctor action should exist");
    assert_eq!(module.id, "core");
    assert_eq!(action.id, "core.doctor");
}

#[test]
fn handle_main_opens_recent_case_prompt_from_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_case_dir = Some("./cases/CASE-123".to_string());
    app.recent_case_dirs = vec![
        "./cases/CASE-123".to_string(),
        "./cases/CASE-045".to_string(),
    ];

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('p'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::Prompt(prompt) = &app.overlay else {
        panic!("expected prompt overlay");
    };
    let case_dir = prompt
        .fields
        .iter()
        .find(|field| field.key == "case_dir")
        .expect("case_dir field should exist");
    assert_eq!(prompt.title, "Summary");
    assert!(matches!(case_dir.kind, FieldKind::Choice));
    assert_eq!(case_dir.options.len(), 2);
    assert!(prompt.help_lines[0].contains("Recent case recall from the main TUI"));
}

#[test]
fn handle_main_opens_recent_artifact_filter_prompt_from_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.artifact_filter_history = crate::app::PersistedArtifactFilterHistory {
        queries: vec!["report-json".to_string(), "timeline".to_string()],
        path_contains: vec!["derived/report".to_string()],
        metadata_contains: vec![],
        categories: vec!["report-json".to_string()],
        exclude_categories: vec![],
        source_commands: vec!["report generate".to_string()],
        device_serials: vec!["emulator-5554".to_string()],
        limits: vec!["100".to_string()],
    };

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('a'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::Prompt(prompt) = &app.overlay else {
        panic!("expected prompt overlay");
    };
    let query = prompt
        .fields
        .iter()
        .find(|field| field.key == "query")
        .expect("query field should exist");
    let limit = prompt
        .fields
        .iter()
        .find(|field| field.key == "limit")
        .expect("limit field should exist");
    assert_eq!(prompt.title, "Artifact search");
    assert!(matches!(query.kind, FieldKind::Choice));
    assert_eq!(query.options.len(), 2);
    assert_eq!(limit.value, "100");
    assert!(prompt.help_lines[0].contains("Artifact recall from the main TUI"));
}

#[test]
fn handle_main_reports_when_recent_case_history_is_missing() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.recent_case_dirs.clear();

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('p'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    assert!(matches!(app.overlay, Overlay::None));
    assert!(app
        .toasts
        .iter()
        .any(|toast| toast.message == "No recent cases in this TUI session yet"));
}

#[test]
fn handle_main_reports_when_artifact_filter_history_is_missing() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.artifact_filter_history = crate::app::PersistedArtifactFilterHistory::default();

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('a'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    assert!(matches!(app.overlay, Overlay::None));
    assert!(app
        .toasts
        .iter()
        .any(|toast| toast.message == "No recent artifact filters saved yet"));
}

#[test]
fn handle_main_opens_case_init_prompt_from_shortcut() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_case_dir = Some("./cases/CASE-123".to_string());

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('n'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::Prompt(prompt) = &app.overlay else {
        panic!("expected prompt overlay");
    };
    let case_dir = prompt
        .fields
        .iter()
        .find(|field| field.key == "case_dir")
        .expect("case_dir field should exist");
    assert_eq!(prompt.title, "Init workspace");
    assert_eq!(case_dir.value, "./cases/CASE-001");
    assert!(prompt.help_lines[0].contains("Quick case init from the main TUI"));
}

#[test]
fn handle_main_opens_case_summary_prompt_even_without_active_case() {
    let callback = none_callback();
    let mut app = App::new(callback);

    let should_quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('o'), KeyModifiers::NONE)),
    );

    assert!(!should_quit);
    let Overlay::Prompt(prompt) = &app.overlay else {
        panic!("expected prompt overlay");
    };
    let case_dir = prompt
        .fields
        .iter()
        .find(|field| field.key == "case_dir")
        .expect("case_dir field should exist");
    assert_eq!(case_dir.value, "./cases/CASE-001");
    assert!(prompt.help_lines[0].contains("set Case directory to open or resume a workspace"));
}

#[test]
fn build_search_prompt_does_not_reuse_other_target_query() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.search = Some(SearchState {
        target: SearchTarget::Output,
        query: "certificate".to_string(),
    });

    let prompt = build_search_prompt(&app, SearchTarget::Modules);

    assert_eq!(prompt.title, "Search Modules");
    assert!(prompt.fields[0].value.is_empty());
    assert!(prompt
        .description
        .as_deref()
        .unwrap_or_default()
        .contains("module names"));
}

// Sequential arrow navigation: the Modules panel renders as a 2-column grid,
// but arrow keys must move ONE position in the flat module list ([1]->[2]->[3])
// instead of one grid row (+2). Regression for the "arrow moves two positions"
// report.

#[test]
fn handle_main_arrow_down_moves_module_selection_one_position() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;
    assert_eq!(app.selected_module, 0);

    let quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Down, KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert_eq!(
        app.selected_module, 1,
        "Down must move one flat position (0 -> 1), not one grid row (0 -> 2)"
    );
}

#[test]
fn handle_main_arrow_up_moves_module_selection_one_position() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;
    app.selected_module = 2;

    let quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Up, KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert_eq!(
        app.selected_module, 1,
        "Up must move one flat position (2 -> 1), not one grid row (2 -> 0)"
    );
}

#[test]
fn handle_main_arrow_down_walks_module_list_sequentially() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;

    for expected in 1..app.modules.len().min(4) {
        let quit = handle_main(
            &mut app,
            Event::Key(KeyEvent::new(KeyCode::Down, KeyModifiers::NONE)),
        );
        assert!(!quit);
        assert_eq!(app.selected_module, expected);
    }
}

#[test]
fn handle_main_arrow_up_stays_at_first_module() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;

    let quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Up, KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert_eq!(app.selected_module, 0);
}

#[test]
fn handle_main_arrow_down_stays_at_last_module() {
    let callback = none_callback();
    let mut app = App::new(callback);
    app.active_panel = Panel::Modules;
    app.selected_module = app.modules.len() - 1;

    let quit = handle_main(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Down, KeyModifiers::NONE)),
    );

    assert!(!quit);
    assert_eq!(app.selected_module, app.modules.len() - 1);
}
