"""KokertechDFS GUI widgets.

This package contains all PySide6 Qt widgets for the desktop
application.  The main entry points are:

- :class:`~kokertechdfs.ui.main_window.MainWindow` — the top-level
application window with header, device dock, module grid, and
status bar.

- :class:`~kokertechdfs.ui.module_window.ModuleWindow` — an
independent popup for selecting and running catalog actions.

- :class:`~kokertechdfs.ui.splash.BootSplash` — the animated boot
splash shown during startup.

Widget hierarchy::

    MainWindow
    ├── _HeaderBar (brand + project label + rain band)
    ├── QDockWidget → DevicePanel (device list + refresh + demo mode)
    ├── _ModuleGrid
    │   ├── _SearchBar (filter)
    │   └── QScrollArea → ModuleCard × N
    └── StatusBar (device count + case + messages)

    ModuleWindow (per-module popup)
    ├── Action list (QListWidget)
    ├── FieldForm (catalog-driven input form)
    └── ResultView (banner + data tree + log + export buttons)
"""
