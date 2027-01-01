"""The floor-check command has to fail for a reason a person can act on.

`scripts/check_python_floor.py` replaced a four-command recipe whose worst step
(`uv pip install -e`) failed with ``Cargo metadata failed. Do you have cargo in
your PATH?`` and no hint that uv strips ``CARGO``. These tests pin each failure
branch to one sentence naming the fix, and pin the gate itself to the declared
floor: ``-m "not integration"`` on 3.12, never on whatever interpreter happens to
be active.
"""

from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load_tool():
    """Load scripts/check_python_floor.py the way the CLI runs it."""
    path = REPO_ROOT / "scripts" / "check_python_floor.py"
    spec = importlib.util.spec_from_file_location("check_python_floor", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_python_floor"] = module
    spec.loader.exec_module(module)
    return module


floor = _load_tool()


def _completed(returncode: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr="")


class TestSetupFailures:
    """Every way the environment can fail to appear gets its own instruction."""

    def test_missing_uv_points_at_the_install_page(self, tmp_path, monkeypatch, capsys) -> None:
        monkeypatch.setattr(floor, "ENV_DIR", tmp_path / ".venv-312")
        monkeypatch.setattr(floor.shutil, "which", lambda _name: None)

        assert floor.ensure_environment() == floor.SETUP_FAILED
        message = capsys.readouterr().err
        assert "uv is not on PATH" in message
        assert "docs.astral.sh/uv" in message

    def test_missing_interpreter_tells_you_to_install_it(
        self, tmp_path, monkeypatch, capsys
    ) -> None:
        monkeypatch.setattr(floor, "ENV_DIR", tmp_path / ".venv-312")
        monkeypatch.setattr(floor.shutil, "which", lambda _name: "uv")
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(1))

        assert floor.ensure_environment() == floor.SETUP_FAILED
        message = capsys.readouterr().err
        assert "uv python install 3.12" in message

    def test_install_failure_names_cargo_and_car(self, monkeypatch, capsys) -> None:
        """The documented recipe died here; uv strips CARGO from maturin's env."""
        tools = {
            "uv": "/tools/uv/uv",
            "cargo": "/home/me/.cargo/bin/cargo",
        }
        monkeypatch.setattr(floor.shutil, "which", lambda name: tools.get(name))
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(1))

        assert floor.install_dependencies() == floor.SETUP_FAILED
        message = capsys.readouterr().err
        assert "maturin" in message
        assert "uv strips CARGO" in message
        # The message carries the platform's own separator: on Windows the
        # same directory prints with backslashes.
        assert str(pathlib.Path(tools["cargo"]).parent) in message

    def test_wrong_interpreter_is_refused_with_the_recreate_hint(self, monkeypatch, capsys) -> None:
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(0, "3.13.2\n"))

        assert floor.check_interpreter() == floor.SETUP_FAILED
        message = capsys.readouterr().err
        assert "Python 3.13, not 3.12" in message
        assert "--recreate" in message

    def test_unrunnable_interpreter_is_refused(self, monkeypatch, capsys) -> None:
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(1))

        assert floor.check_interpreter() == floor.SETUP_FAILED
        assert "--recreate" in capsys.readouterr().err


class TestInterpreterDetection:
    def test_version_is_read_from_the_environment_python(self, monkeypatch) -> None:
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(0, "3.12.10\n"))

        assert floor.interpreter_version() == (3, 12)
        assert floor.check_interpreter() == 0

    def test_unparseable_output_is_not_taken_as_a_match(self, monkeypatch) -> None:
        monkeypatch.setattr(
            floor, "run", lambda *_args, **_kwargs: _completed(0, "not a version\n")
        )

        assert floor.interpreter_version() is None

    def test_the_environment_python_sits_where_the_platform_puts_it(self) -> None:
        path = floor.env_python()
        assert path.parent.name == ("Scripts" if sys.platform == "win32" else "bin")
        assert path.name.startswith("python")


class TestTheGate:
    def test_gate_runs_pytest_offline_and_excludes_integration(self, monkeypatch) -> None:
        captured: dict[str, object] = {}

        def fake_run(command, *, env=None, capture_output=False):
            captured["command"] = list(command)
            captured["env"] = dict(env or {})
            return _completed(0)

        monkeypatch.setattr(floor, "run", fake_run)

        assert floor.run_gate(extra_args=("tests/gui/test_device_panel.py", "-q")) == 0
        command = captured["command"]
        assert command[1:4] == ["-m", "pytest", "-m"]
        assert floor.EXCLUDED_MARKER in command
        assert command[-2:] == ["tests/gui/test_device_panel.py", "-q"]
        assert captured["env"]["QT_QPA_PLATFORM"] == "offscreen"

    def test_gate_failure_does_not_suggest_deselecting(self, monkeypatch, capsys) -> None:
        monkeypatch.setattr(floor, "run", lambda *_args, **_kwargs: _completed(1))

        assert floor.run_gate() == 1
        message = capsys.readouterr().err
        assert "fix the failure" in message
        assert "narrowing the matrix" in message

    def test_a_failed_setup_step_stops_before_the_next_one(self, monkeypatch) -> None:
        """A missing environment must not be followed by an interpreter probe."""
        called: list[str] = []

        def ensure(**_kwargs):
            called.append("ensure")
            return floor.SETUP_FAILED

        def check(*_args):
            called.append("check")
            return 0

        monkeypatch.setattr(floor, "ensure_environment", ensure)
        monkeypatch.setattr(floor, "check_interpreter", check)

        assert floor.main([]) == floor.SETUP_FAILED
        assert called == ["ensure"]

    def test_a_missing_executable_is_a_setup_failure_not_a_traceback(
        self, monkeypatch, capsys
    ) -> None:
        def explode(*_args, **_kwargs):
            raise FileNotFoundError(2, "The system cannot find the file specified")

        monkeypatch.setattr(floor.subprocess, "run", explode)
        assert isinstance(floor.run(["definitely-not-a-command"]), subprocess.CompletedProcess)
        assert floor.run(["definitely-not-a-command"]).returncode == floor.COMMAND_MISSING
        assert floor.interpreter_version() is None
        assert floor.check_interpreter() == floor.SETUP_FAILED
        assert "--recreate" in capsys.readouterr().err

    def test_a_mistyped_flag_is_rejected_before_anything_runs(self, monkeypatch) -> None:
        """A typo must not cost a rebuild and then surface as a pytest error."""
        monkeypatch.setattr(floor, "ensure_environment", lambda **_kwargs: pytest.fail("ran"))

        with pytest.raises(SystemExit) as exit_info:
            floor.main(["--recreat"])

        assert exit_info.value.code == 2

    def test_arguments_after_double_dash_reach_pytest(self, monkeypatch) -> None:
        forwarded: list[tuple[str, ...]] = []
        monkeypatch.setattr(floor, "ensure_environment", lambda **_kwargs: 0)
        monkeypatch.setattr(floor, "check_interpreter", lambda *_args: 0)
        monkeypatch.setattr(floor, "install_dependencies", lambda *_args: 0)
        monkeypatch.setattr(
            floor,
            "run_gate",
            lambda *, extra_args=(): forwarded.append(tuple(extra_args)) or 0,
        )

        assert floor.main(["--", "tests/unit/test_case_store.py", "-k", "manifest"]) == 0
        assert forwarded == [("tests/unit/test_case_store.py", "-k", "manifest")]


def test_the_documented_environment_is_gitignored() -> None:
    """The side-by-side env must never become reviewable content."""
    ignored = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".venv-*/" in ignored
    assert floor.ENV_DIR.name == ".venv-312"
