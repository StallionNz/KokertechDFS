use crossterm::event::{Event, KeyEventKind};

use crate::app::{App, Overlay};

mod helpers;
mod main;
mod overlays;
#[cfg(test)]
mod tests;

#[cfg(test)]
use self::main::build_search_prompt;
use self::main::handle_main;
#[cfg(test)]
use self::overlays::submit_prompt;
use self::overlays::{
    handle_action_menu, handle_config, handle_confirm, handle_help, handle_prompt,
    handle_result_view,
};

pub fn handle_event(app: &mut App, event: Event) -> bool {
    // Windows reports both halves of every keystroke: a ``Press`` and, when the
    // key comes back up, a ``Release``.  Handling both ran every binding twice,
    // so one arrow press moved the selection two rows and Enter could fire an
    // action as the key was released.  Only the key-down edge drives the UI.
    if let Event::Key(key) = &event {
        if key.kind == KeyEventKind::Release {
            return false;
        }
    }
    let overlay = std::mem::replace(&mut app.overlay, Overlay::None);
    let (quit, next_overlay) = match overlay {
        Overlay::Help => handle_help(app, event),
        Overlay::Config => handle_config(app, event),
        Overlay::Prompt(state) => handle_prompt(app, event, state),
        Overlay::Confirm(state) => handle_confirm(app, event, state),
        Overlay::ActionMenu(state) => handle_action_menu(app, event, state),
        Overlay::ResultView(state) => handle_result_view(app, event, state),
        Overlay::None => {
            // handle_main opens overlays (Help/Prompt/ActionMenu/...) as a
            // side effect on app.overlay; preserve whatever it set instead of
            // hardcoding None (which used to discard the overlay immediately).
            let quit = handle_main(app, event);
            (quit, std::mem::replace(&mut app.overlay, Overlay::None))
        }
    };
    app.overlay = next_overlay;
    quit
}
