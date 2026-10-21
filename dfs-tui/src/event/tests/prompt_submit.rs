use super::*;

#[test]
fn prompt_text_input_types_one_character_per_press() {
    // On Windows a keystroke arrives as a Press *and* a Release; the search
    // prompt is the surface where double handling was most visible, because
    // every typed character was inserted twice.
    let mut app = App::new(none_callback());
    app.overlay = Overlay::Prompt(build_search_prompt(&app, SearchTarget::Modules));

    assert!(!handle_event(
        &mut app,
        Event::Key(KeyEvent::new(KeyCode::Char('t'), KeyModifiers::NONE))
    ));
    assert!(!handle_event(
        &mut app,
        Event::Key(KeyEvent::new_with_kind(
            KeyCode::Char('t'),
            KeyModifiers::NONE,
            KeyEventKind::Release,
        ))
    ));

    let Overlay::Prompt(state) = &app.overlay else {
        panic!("expected the search prompt, got {:?}", app.overlay);
    };
    assert_eq!(
        state.fields[state.index].value, "t",
        "one press must type one character"
    );
}

#[test]
fn submit_prompt_search_reports_apply_and_clear() {
    let callback = none_callback();
    let mut app = App::new(callback);

    submit_prompt(
        &mut app,
        PromptTarget::Search {
            target: SearchTarget::Output,
        },
        serde_json::json!({"query": "hook payload"}),
    );

    assert!(app
        .toasts
        .iter()
        .any(|toast| toast.message == "Filtering output by \"hook payload\""));

    submit_prompt(
        &mut app,
        PromptTarget::Search {
            target: SearchTarget::Output,
        },
        serde_json::json!({"query": "   "}),
    );

    assert!(app.search.is_none());
    assert!(app
        .logs
        .iter()
        .any(|entry| entry.message == "Cleared output filter"));
}

#[test]
fn submit_prompt_export_without_result_shows_toast() {
    let callback = none_callback();
    let mut app = App::new(callback);

    submit_prompt(
        &mut app,
        PromptTarget::Export,
        serde_json::json!({"format": "json", "output": "export.json"}),
    );

    assert!(app
        .toasts
        .iter()
        .any(|toast| toast.message == "No result available to export"));
}
