"""The module reference is generated, and stays in sync with the catalogue.

`docs/MODULES_REFERENCE.md` is what the desktop GUI opens from Help / F1. It is
generated from the Rust action catalogue (`dfs-tui/src/app/catalog/`) by
`scripts/gen_modules_reference.py`, so this test exists to catch the one failure
mode a generated committed file has: drifting from its source.

Regression context: before this, the file did not exist at all, so the GUI's Help
entry reported "Module reference not found" and two GUI tests failed (scan
finding F-1).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts" / "gen_modules_reference.py"
DOC = ROOT / "docs" / "MODULES_REFERENCE.md"


def _load_generator():
    """Import the generator script by path (``scripts/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_modules_reference", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestModuleReferenceGeneration:
    """The committed reference matches a fresh generation."""

    def test_generator_exists(self) -> None:
        assert GENERATOR.is_file()

    def test_reference_is_committed(self) -> None:
        assert DOC.is_file(), "docs/MODULES_REFERENCE.md must be committed for Help/F1"

    def test_reference_matches_fresh_generation(self) -> None:
        """Regenerating must produce exactly the committed bytes (no drift)."""
        generator = _load_generator()
        committed = DOC.read_text(encoding="utf-8")
        assert generator.render(generator.build_catalog()) == committed


class TestModuleReferenceCoverage:
    """Every module and action in the catalogue appears in the reference."""

    def test_every_module_and_action_is_documented(self) -> None:
        generator = _load_generator()
        modules = generator.build_catalog()
        text = DOC.read_text(encoding="utf-8")

        assert modules, "the catalogue parsed no modules — the parser is broken"

        missing: list[str] = []
        for module in modules:
            if f"## {module.label}" not in text:
                missing.append(f"module {module.id}")
            for action in module.actions:
                if f"`{action.id}`" not in text:
                    missing.append(f"action {action.id}")
        assert not missing, f"not documented in the reference: {missing}"

    def test_catalogue_parses_both_module_styles(self) -> None:
        """`exploitation.rs` uses struct literals; every other file uses helpers."""
        generator = _load_generator()
        modules = {module.id: module for module in generator.build_catalog()}

        # Helper-constructor style (the majority).
        assert modules["credentials"].label == "Credentials"
        assert any(a.id == "credentials.pin" for a in modules["credentials"].actions)
        # Raw struct-literal style.
        assert modules["exploit"].label == "Exploitation"
        assert any(a.id.startswith("exploit.") for a in modules["exploit"].actions)

    def test_module_descriptions_are_carried_across(self) -> None:
        """Module prose from module_metadata.rs reaches the reference."""
        generator = _load_generator()
        text = DOC.read_text(encoding="utf-8")
        for module in generator.build_catalog():
            if module.description:
                assert module.description in text, f"missing description for {module.id}"

    def test_reference_states_undocumented_actions_explicitly(self) -> None:
        """An action with no catalogue description is visibly marked, not blank."""
        generator = _load_generator()
        undocumented = [
            action
            for module in generator.build_catalog()
            for action in module.actions
            if not action.description
        ]
        text = DOC.read_text(encoding="utf-8")
        if undocumented:
            assert generator._UNDOCUMENTED in text
