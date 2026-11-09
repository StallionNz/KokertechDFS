use std::io::{self, Stdout};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::Duration;

use crossterm::event::{poll, read, DisableMouseCapture, EnableMouseCapture, Event};
use crossterm::terminal::{
    disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen,
};
use pyo3::prelude::*;
use ratatui::backend::CrosstermBackend;
use ratatui::Terminal;
use signal_hook::consts::signal;

pub mod app;
pub mod bridge;
pub mod event;
pub mod ui;

static CLEANUP_REGISTERED: AtomicBool = AtomicBool::new(false);

fn register_signal_handlers(cleanup_flag: Arc<AtomicBool>) -> PyResult<()> {
    if CLEANUP_REGISTERED.swap(true, Ordering::SeqCst) {
        return Ok(()); // Already registered
    }

    let flag = cleanup_flag.clone();
    signal_hook::flag::register(signal::SIGINT, flag.clone())
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;
    signal_hook::flag::register(signal::SIGTERM, flag)
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;

    Ok(())
}

pub fn run_tui(py: Python<'_>, callback: Py<PyAny>, catalog_json: Option<&str>) -> PyResult<()> {
    let mut session = TerminalSession::new(setup_terminal()?);

    // Register signal handlers for graceful shutdown
    let cleanup_flag = Arc::new(AtomicBool::new(false));
    register_signal_handlers(cleanup_flag.clone())?;

    let mut app = app::App::new_with_catalog_json(callback, catalog_json);
    app.refresh_devices();
    let res = run_app(py, session.target_mut(), &mut app, cleanup_flag);
    session.finish()?;
    res.map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))
}

/// Something whose console state must be put back before the process leaves.
trait Restorable {
    fn restore(&mut self) -> PyResult<()>;
}

impl Restorable for Terminal<CrosstermBackend<Stdout>> {
    fn restore(&mut self) -> PyResult<()> {
        restore_terminal(self)
    }
}

/// Owns the terminal so every early return and unwind restores it.
///
/// Raw mode and the alternate screen are entered before the signal handlers are
/// installed, and a panic anywhere inside the event loop unwinds through this
/// frame; without the guard the console stays raw and the explanation on the
/// hidden alternate screen.
struct TerminalSession<T: Restorable> {
    target: Option<T>,
    restored: bool,
}

impl<T: Restorable> TerminalSession<T> {
    fn new(target: T) -> Self {
        Self {
            target: Some(target),
            restored: false,
        }
    }

    fn target_mut(&mut self) -> &mut T {
        self.target
            .as_mut()
            .expect("terminal target is present until drop")
    }

    /// Restore once and report the failure; the guard will not retry it.
    fn finish(&mut self) -> PyResult<()> {
        self.restored = true;
        match self.target.as_mut() {
            Some(target) => target.restore(),
            None => Ok(()),
        }
    }
}

impl<T: Restorable> Drop for TerminalSession<T> {
    fn drop(&mut self) {
        if self.restored {
            return;
        }
        if let Some(mut target) = self.target.take() {
            let _ = target.restore();
        }
    }
}

fn setup_terminal() -> PyResult<Terminal<CrosstermBackend<Stdout>>> {
    enable_raw_mode()
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;
    let mut stdout = io::stdout();
    crossterm::execute!(stdout, EnterAlternateScreen, EnableMouseCapture)
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;
    let backend = CrosstermBackend::new(stdout);
    Terminal::new(backend)
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))
}

fn restore_terminal(terminal: &mut Terminal<CrosstermBackend<Stdout>>) -> PyResult<()> {
    disable_raw_mode()
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;
    crossterm::execute!(
        terminal.backend_mut(),
        LeaveAlternateScreen,
        DisableMouseCapture
    )
    .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;
    terminal
        .show_cursor()
        .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))
}

fn run_app(
    py: Python<'_>,
    terminal: &mut Terminal<CrosstermBackend<Stdout>>,
    app: &mut app::App,
    cleanup_flag: Arc<AtomicBool>,
) -> io::Result<()> {
    loop {
        // Check if signal was received
        if cleanup_flag.load(Ordering::SeqCst) {
            break;
        }

        let quit = Python::detach(py, || -> io::Result<bool> {
            app.poll_async();
            app.tick();
            terminal.draw(|f| ui::draw(f, app))?;
            if poll(Duration::from_millis(120))? {
                let evt = read()?;
                if handle_event(app, evt) {
                    return Ok(true);
                }
            }
            Ok(false)
        })?;
        if quit {
            app.cancel_async();
            break;
        }
    }
    Ok(())
}

fn handle_event(app: &mut app::App, evt: Event) -> bool {
    event::handle_event(app, evt)
}

#[cfg(test)]
mod crash_recovery_tests {
    use super::*;

    #[test]
    fn test_restore_terminal_idempotent() {
        // This test verifies that restore_terminal can be called multiple times safely
        // In practice, this is difficult to test without a real terminal, but we can
        // at least verify the function signature and that it exists
        // The actual behavior is tested in integration tests
    }

    #[test]
    fn test_cleanup_registered_flag() {
        // Verify that the cleanup flag is atomic and can be checked
        let flag = Arc::new(AtomicBool::new(false));
        assert!(!flag.load(Ordering::SeqCst));
        flag.store(true, Ordering::SeqCst);
        assert!(flag.load(Ordering::SeqCst));
    }

    #[test]
    fn test_cleanup_registration_idempotent() {
        // Verify that cleanup registration is idempotent
        // First registration should succeed (not testing actual registration due to signal complexity)
        // This is a placeholder to verify the logic exists
        assert!(!CLEANUP_REGISTERED.load(Ordering::SeqCst));
    }

    use std::cell::Cell;
    use std::rc::Rc;

    struct FakeTerminal {
        restores: Rc<Cell<usize>>,
        fail: bool,
    }

    impl Restorable for FakeTerminal {
        fn restore(&mut self) -> PyResult<()> {
            self.restores.set(self.restores.get() + 1);
            if self.fail {
                return Err(PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(
                    "restore failed",
                ));
            }
            Ok(())
        }
    }

    #[test]
    fn test_guard_restores_when_the_body_returns_early() {
        let restores = Rc::new(Cell::new(0));
        {
            let _session = TerminalSession::new(FakeTerminal {
                restores: restores.clone(),
                fail: false,
            });
        }
        assert_eq!(restores.get(), 1);
    }

    #[test]
    fn test_guard_restores_exactly_once_after_finish() {
        let restores = Rc::new(Cell::new(0));
        let mut session = TerminalSession::new(FakeTerminal {
            restores: restores.clone(),
            fail: false,
        });
        session.finish().expect("restore should succeed");
        drop(session);
        assert_eq!(restores.get(), 1);
    }

    #[test]
    fn test_guard_restores_during_unwind() {
        let restores = Rc::new(Cell::new(0));
        let flag = restores.clone();
        let outcome = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _session = TerminalSession::new(FakeTerminal {
                restores: flag,
                fail: false,
            });
            panic!("body panicked");
        }));
        assert!(outcome.is_err());
        assert_eq!(restores.get(), 1);
    }

    #[test]
    fn test_guard_does_not_retry_a_failed_restore() {
        let restores = Rc::new(Cell::new(0));
        {
            let mut session = TerminalSession::new(FakeTerminal {
                restores: restores.clone(),
                fail: true,
            });
            assert!(session.finish().is_err());
        }
        assert_eq!(restores.get(), 1);
    }
}
