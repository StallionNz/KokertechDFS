"""`dfs_headless_cli/action_field_specs.py` is generated, and nothing checked that.

`AGENTS.md` rule 6 lists three generated artifacts and forbids hand-editing any of
them. Two were guarded: `scripts/gen_modules_reference.py --check` and
`scripts/pin_frida_bridge.py`, both wired into CI. This one — the catalogue every
desktop form is built from — had only a docstring claim of idempotency, and the
claim was false on the platform the GUI ships to: `Path.write_text` without
``newline="\\n"`` translates every line to ``os.linesep``, so a fresh generation on
Windows was CRLF while the committed file was LF (measured: 138,080 bytes against
133,201, a 4,879-byte difference that is exactly one carriage return per line).

So these tests pin three things: the committed file still matches a fresh
generation, the generator writes POSIX line endings regardless of platform, and
``--check`` exists for CI to run and refuses both drift and a missing target.
"""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts" / "gen_field_specs.py"
SPECS = ROOT / "dfs_headless_cli" / "action_field_specs.py"


def _load_generator():
    """Import the generator script by path (``scripts/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_field_specs", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestFieldSpecsGeneration:
    """The committed catalogue matches what the generator produces."""

    def test_generator_and_generated_file_exist(self) -> None:
        assert GENERATOR.is_file()
        assert SPECS.is_file(), "the GUI imports this catalogue at form-build time"

    def test_committed_specs_match_a_fresh_generation(self) -> None:
        """The committed catalogue still describes the real actions and fields."""
        generator = _load_generator()
        assert generator.compare(*generator.build_specs(), SPECS) == []

    def test_generated_output_uses_posix_line_endings(self) -> None:
        """A CRLF generation on Windows is the bug this guard was born from."""
        generator = _load_generator()
        rendered = generator.render(*generator.build_specs())
        assert "\r\n" not in rendered, (
            "the generator translated line endings; write with newline='\\n'"
        )

    def test_the_guard_is_not_vacuous(self, tmp_path: pathlib.Path) -> None:
        """A hand-edit has to trip it, or the guard proves nothing.

        The drifted file is built from the freshly generated tables so the test
        does not depend on how ``ruff format`` lays them out — it flips exactly
        one field's ``required`` flag, which is the shape of a real hand-edit.
        """
        generator = _load_generator()
        specs, device_flags, confirm_flags = generator.build_specs()
        action_id = sorted(specs)[0]
        field = dict(specs[action_id][0])
        field["required"] = not field["required"]

        drifted = tmp_path / "action_field_specs.py"
        drifted.write_text(
            "ACTION_FIELD_SPECS = {"
            f"{action_id!r}: ({field!r},)"
            "}\n"
            "ACTION_DEVICE_FLAGS = {}\n"
            "ACTION_CONFIRM_FLAGS = {}\n",
            encoding="utf-8",
        )

        problems = generator.compare(specs, device_flags, confirm_flags, drifted)
        assert any("field drift" in problem for problem in problems), problems
        assert any(action_id in problem for problem in problems), problems


class TestFieldSpecsCheckMode:
    """``--check`` is what CI runs; it must fail loudly and not write."""

    def test_check_passes_on_the_committed_file(self) -> None:
        generator = _load_generator()
        assert generator.main(["--check"]) == 0

    def test_check_fails_on_drift_without_rewriting(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        target = tmp_path / "action_field_specs.py"
        # The stub has to be importable on every Python in the matrix: without
        # the postponed-annotations import, 3.12 evaluates `Any` in the
        # annotation and the check dies with NameError instead of reporting drift.
        drifted = (
            "from __future__ import annotations\n"
            "\n"
            "from typing import Any\n"
            "\n"
            "ACTION_FIELD_SPECS: dict[str, tuple[dict[str, Any], ...]] = {}\n"
            "ACTION_DEVICE_FLAGS: dict[str, bool] = {}\n"
            "ACTION_CONFIRM_FLAGS: dict[str, bool] = {}\n"
        )
        target.write_text(drifted, encoding="utf-8")

        assert generator.main(["--check", "--out", str(target)]) == 1
        assert target.read_text(encoding="utf-8") == drifted, "a check must not write"

    def test_check_fails_when_the_target_is_missing(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        assert generator.main(["--check", "--out", str(tmp_path / "absent.py")]) == 1
