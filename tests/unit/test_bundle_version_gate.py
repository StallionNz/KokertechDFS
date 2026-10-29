"""A frozen bundle must report the version in `pyproject.toml`, not just exit 0.

On 2026-10-28 a bundle reporting `KokertechDFS v1.2.0 (engine dfs v1.2.0)` sat in
`dist/kokertechdfs` beside a 1.3.0 wheel and sdist. The bundle job ran each
`dfs.exe --version` and checked only that it exited 0, so the stale artifact
passed every gate that looked at it — the frozen bundle is the largest thing a
user downloads, and it was the one artifact nothing compared against the release
number.

`scripts/check_bundle_version.py` is that comparison: it reads the expected
version from `pyproject.toml` and refuses a bundle whose product or engine
version differs. These tests pin the three outcomes — matching, mismatching, and
not measurable — because "could not read a version" must never pass silently.

# covers: scripts.check_bundle_version
"""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys
import tomllib
import types

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

EXPECTED = "1.3.0"
MATCHING = "KokertechDFS v1.3.0 (engine dfs v1.3.0)"


def _load_gate():
    """Import `scripts/check_bundle_version.py` by path; `scripts/` is not a package."""
    path = REPO_ROOT / "scripts" / "check_bundle_version.py"
    spec = importlib.util.spec_from_file_location("check_bundle_version", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_bundle_version"] = module
    spec.loader.exec_module(module)
    return module


def _runner(stdout: str, returncode: int = 0):
    """Stand in for `subprocess.run`, recording the argv it was handed."""

    def run(argv, **_kwargs):
        run.calls.append(list(argv))
        return types.SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")

    run.calls = []
    return run


@pytest.fixture
def exe(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "dfs.exe"
    path.write_bytes(b"MZ")
    return path


def test_a_bundle_reporting_the_pyproject_version_passes(exe: pathlib.Path) -> None:
    gate = _load_gate()

    assert gate.check_executable(exe, EXPECTED, _runner(MATCHING)).status == gate.OK


def test_a_stale_bundle_fails_even_though_it_answers_version(exe: pathlib.Path) -> None:
    """The 1.2.0 bundle beside the 1.3.0 wheel: exit 0, wrong number."""
    gate = _load_gate()

    result = gate.check_executable(
        exe, EXPECTED, _runner("KokertechDFS v1.2.0 (engine dfs v1.2.0)\n")
    )

    assert result.status == gate.MISMATCH
    assert "1.2.0" in result.detail and EXPECTED in result.detail


def test_an_engine_version_that_lags_the_product_version_fails(exe: pathlib.Path) -> None:
    """`dfs.__version__` and the bundled `dfs_core` can be frozen apart."""
    gate = _load_gate()

    result = gate.check_executable(
        exe, EXPECTED, _runner("KokertechDFS v1.3.0 (engine dfs v1.2.9)")
    )

    assert result.status == gate.MISMATCH
    assert "1.2.9" in result.detail


def test_output_that_is_not_a_version_line_is_not_a_pass(exe: pathlib.Path) -> None:
    gate = _load_gate()

    result = gate.check_executable(exe, EXPECTED, _runner("Traceback (most recent call last):"))

    assert result.status == gate.UNCHECKED
    assert "Traceback" in result.detail


def test_a_version_command_that_fails_is_not_a_pass(exe: pathlib.Path) -> None:
    gate = _load_gate()

    result = gate.check_executable(exe, EXPECTED, _runner(MATCHING, returncode=1))

    assert result.status == gate.UNCHECKED
    assert "exited 1" in result.detail


def test_an_unbuilt_bundle_is_not_a_pass(tmp_path: pathlib.Path) -> None:
    gate = _load_gate()

    result = gate.check_executable(tmp_path / "dfs.exe", EXPECTED, _runner(MATCHING))

    assert result.status == gate.UNCHECKED
    assert "not built" in result.detail


def test_an_executable_that_cannot_be_started_is_not_a_pass(exe: pathlib.Path) -> None:
    gate = _load_gate()

    def raises(argv, **_kwargs):
        raise OSError("not a valid Win32 application")

    result = gate.check_executable(exe, EXPECTED, raises)

    assert result.status == gate.UNCHECKED
    assert "not a valid Win32 application" in result.detail


def test_the_expected_version_is_the_one_in_pyproject() -> None:
    gate = _load_gate()
    manifest = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert gate.expected_version() == manifest["project"]["version"]


@pytest.fixture
def built_bundles(tmp_path: pathlib.Path) -> pathlib.Path:
    gate = _load_gate()
    for bundle in gate.BUNDLE_EXECUTABLES:
        (tmp_path / bundle.parent).mkdir(parents=True, exist_ok=True)
        (tmp_path / bundle).write_bytes(b"MZ")
    return tmp_path


def test_main_passes_when_both_bundles_match(built_bundles: pathlib.Path) -> None:
    gate = _load_gate()

    assert gate.main([str(built_bundles)], EXPECTED, _runner(MATCHING)) == gate.PASS


def test_main_fails_on_a_stale_bundle(built_bundles: pathlib.Path) -> None:
    gate = _load_gate()
    stale = "KokertechDFS v1.2.0 (engine dfs v1.2.0)"

    exit_code = gate.main([str(built_bundles)], EXPECTED, _runner(stale))

    assert exit_code == gate.FAILED


def test_main_reports_an_unmeasurable_bundle_with_the_setup_code(
    tmp_path: pathlib.Path,
) -> None:
    """A missing bundle is a build problem, not a version mismatch."""
    gate = _load_gate()

    assert gate.main([str(tmp_path)], EXPECTED, _runner(MATCHING)) == gate.SETUP_FAILED


def test_the_gate_is_wired_into_the_bundle_and_release_jobs() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert workflow.count("scripts/check_bundle_version.py dist/") >= 2
    # The older step printed the version without comparing it, which is how a
    # 1.2.0 bundle passed a 1.3.0 build.
    assert "Both frozen executables answer --version" not in workflow


def test_the_checked_executables_are_the_built_ones() -> None:
    gate = _load_gate()

    assert [path.as_posix() for path in gate.BUNDLE_EXECUTABLES] == [
        "kokertechdfs/dfs.exe",
        "dfs/dfs.exe",
    ]


@pytest.mark.parametrize("stdout", ["", "KokertechDFS\n", "v1.3.0"])
def test_parse_rejects_shapes_that_hide_the_engine_version(stdout: str) -> None:
    gate = _load_gate()

    assert gate.parse_version_line(stdout) is None


def test_parse_accepts_the_shipped_line_with_its_trailing_newline() -> None:
    gate = _load_gate()

    assert gate.parse_version_line(MATCHING + "\r\n") == ("1.3.0", "1.3.0")


def test_the_installed_console_script_is_checked_like_a_bundle(exe: pathlib.Path) -> None:
    """`--exe` runs the same comparison on a script the wheel installed."""
    gate = _load_gate()

    assert gate.main(["--exe", str(exe)], EXPECTED, _runner(MATCHING)) == gate.PASS


def test_an_installed_script_reporting_another_version_fails(
    exe: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    "A wheel left in dist/ from an earlier version installs a console script that says so."
    gate = _load_gate()

    exit_code = gate.main(
        ["--exe", str(exe)], EXPECTED, _runner("KokertechDFS v1.2.0 (engine dfs v1.2.0)")
    )

    assert exit_code == gate.FAILED
    assert "installed cli version" in capsys.readouterr().err


def test_an_absent_console_script_is_a_setup_failure_not_a_pass(
    tmp_path: pathlib.Path,
) -> None:
    gate = _load_gate()

    exit_code = gate.main(["--exe", str(tmp_path / "bin" / "dfs")], EXPECTED, _runner(MATCHING))

    assert exit_code == gate.SETUP_FAILED


def test_a_tag_that_names_the_pyproject_version_passes() -> None:
    gate = _load_gate()

    result = gate.check_tag("v1.4.0", "1.4.0")

    assert result.status == gate.OK
    assert "1.4.0" in result.detail


def test_a_tag_over_another_version_fails() -> None:
    """`v1.4.0` over a 1.3.1 tree would publish dfs-1.3.1 under the wrong release."""
    gate = _load_gate()

    result = gate.check_tag("v1.4.0", "1.3.1")

    assert result.status == gate.MISMATCH
    assert "v1.4.0" in result.detail and "1.3.1" in result.detail


def test_a_tag_that_is_not_a_version_is_not_a_pass() -> None:
    gate = _load_gate()

    assert gate.check_tag("vNext", "1.4.0").status == gate.UNCHECKED
    assert gate.check_tag("", "1.4.0").status == gate.UNCHECKED


def test_main_compares_the_tag_and_returns_the_matching_exit_status() -> None:
    gate = _load_gate()

    assert gate.main(["--tag", "v1.4.0"], "1.4.0", _runner(MATCHING)) == gate.PASS
    assert gate.main(["--tag", "v1.4.0"], "1.3.1", _runner(MATCHING)) == gate.FAILED
    assert gate.main(["--tag", "latest"], "1.4.0", _runner(MATCHING)) == gate.SETUP_FAILED


def test_the_wheel_smoke_step_compares_the_installed_version() -> None:
    """Printing the line was the bundle gate's old bug on the wheel's entry point."""
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    # The command is wrapped over two lines with a shell continuation.
    assert re.search(r"check_bundle_version\.py\s*\\?\s*--exe", workflow) is not None
    assert '"$RUNNER_TEMP/wheel-smoke/bin/dfs" --version' not in workflow
