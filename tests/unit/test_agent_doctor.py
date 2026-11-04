"""The doctor is only worth running if its verdicts are right.

Each check answers a question a session otherwise spends rounds on: is this the
project venv, is the tree clean, is the shipped bundle older than the extension
it was built from, do the documentation guards still pass. These tests pin the
verdict logic — including the difference between "warn" (expected on a working
machine) and "fail" (stop and fix) — with injected runners so no test depends on
this machine's git state, cargo, or bundle.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOCTOR = ROOT / "scripts" / "agent_doctor.py"


def _load_doctor():
    spec = importlib.util.spec_from_file_location("agent_doctor", DOCTOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so the module
    # has to be registered before it is executed, the way import machinery does.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _runner(responses: dict[tuple[str, ...], tuple[int, str]]):
    def run(command):
        key = tuple(command)
        assert key in responses, f"unexpected command: {key}"
        return responses[key]

    return run


class TestPython:
    def test_project_venv_is_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        finding = doctor.check_python(
            tmp_path, prefix=str(tmp_path / ".venv"), executable="python.exe", version=(3, 14, 0)
        )
        assert finding.status == "ok"

    def test_foreign_interpreter_warns(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        finding = doctor.check_python(
            tmp_path, prefix="C:/Python314", executable="python.exe", version=(3, 14, 0)
        )
        assert finding.status == "warn"
        assert ".venv" in finding.detail

    def test_below_the_floor_fails(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        finding = doctor.check_python(
            tmp_path, prefix=str(tmp_path / ".venv"), executable="python.exe", version=(3, 11, 9)
        )
        assert finding.status == "fail"


class TestGit:
    def test_clean_tree_is_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        run = _runner(
            {
                ("git", "rev-parse", "--short", "HEAD"): (0, "abc1234"),
                ("git", "branch", "--show-current"): (0, "main"),
                ("git", "log", "-1", "--format=%s"): (0, "feat: something"),
                ("git", "status", "--porcelain"): (0, ""),
            }
        )
        finding = doctor.check_git(tmp_path, runner=run)
        assert finding.status == "ok"
        assert "abc1234" in finding.detail

    def test_dirty_tree_warns_with_the_count(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        run = _runner(
            {
                ("git", "rev-parse", "--short", "HEAD"): (0, "abc1234"),
                ("git", "branch", "--show-current"): (0, "main"),
                ("git", "log", "-1", "--format=%s"): (0, "feat: something"),
                ("git", "status", "--porcelain"): (0, " M a.py\n?? b.py\n"),
            }
        )
        finding = doctor.check_git(tmp_path, runner=run)
        assert finding.status == "warn"
        assert "2 uncommitted" in finding.detail

    def test_missing_repository_fails(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        run = _runner(
            {("git", "rev-parse", "--short", "HEAD"): (128, "fatal: not a git repository")}
        )
        assert doctor.check_git(tmp_path, runner=run).status == "fail"


class TestDist:
    def _bundle(self, tmp_path: pathlib.Path) -> pathlib.Path:
        bundle = tmp_path / "dist" / "kokertechdfs" / "KokertechDFS.exe"
        bundle.parent.mkdir(parents=True)
        bundle.write_bytes(b"exe")
        return bundle

    def _extension(self, tmp_path: pathlib.Path, age_seconds: float) -> pathlib.Path:
        extension = tmp_path / "dfs" / "dfs_core.cp314-win_amd64.pyd"
        extension.parent.mkdir(parents=True, exist_ok=True)
        extension.write_bytes(b"pyd")
        stamp = time.time() - age_seconds
        import os

        os.utime(extension, (stamp, stamp))
        return extension

    def test_missing_bundle_warns(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        assert doctor.check_dist(tmp_path).status == "warn"

    def test_bundle_older_than_the_extension_warns(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        bundle = self._bundle(tmp_path)
        stamp = time.time() - 86400
        import os

        os.utime(bundle, (stamp, stamp))
        self._extension(tmp_path, age_seconds=60)
        finding = doctor.check_dist(tmp_path)
        assert finding.status == "warn"
        assert "older" in finding.detail

    def test_fresh_bundle_is_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        self._bundle(tmp_path)
        self._extension(tmp_path, age_seconds=86400)
        assert doctor.check_dist(tmp_path).status == "ok"


class TestGuards:
    def test_clean_guards_are_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        run = _runner(
            {
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_doc_paths.py"),
                    "--root",
                    str(tmp_path),
                ): (0, "document citations: ok"),
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_agent_assets.py"),
                    "--root",
                    str(tmp_path),
                ): (0, "skill assets: ok"),
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_track_registry.py"),
                    "--root",
                    str(tmp_path),
                ): (0, "track registry: 3 active, 1 archived, counts agree"),
            }
        )
        findings = doctor.check_guards(tmp_path, runner=run)
        assert [finding.status for finding in findings] == ["ok", "ok", "ok"]

    def test_broken_citation_fails(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        run = _runner(
            {
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_doc_paths.py"),
                    "--root",
                    str(tmp_path),
                ): (1, "AGENTS.md: dfs/gone.py does not exist"),
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_agent_assets.py"),
                    "--root",
                    str(tmp_path),
                ): (1, "no skill directories with a SKILL.md under x"),
                (
                    doctor.sys.executable,
                    str(doctor.SCRIPTS / "check_track_registry.py"),
                    "--root",
                    str(tmp_path),
                ): (1, "conductor/tracks.md: section 'alpha says 2 not started, the plans say 1"),
            }
        )
        findings = doctor.check_guards(tmp_path, runner=run)
        assert [finding.status for finding in findings] == ["fail", "warn", "fail"]


class TestWheel:
    def _source(self, tmp_path: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
        for relative, content in files.items():
            path = tmp_path / "dfs" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return tmp_path / "dfs"

    def test_source_tree_install_is_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        source = self._source(tmp_path, {"core.py": "value = 1\n"})
        finding = doctor.check_wheel(tmp_path, installed=source)
        assert finding.status == "ok"
        assert "source tree" in finding.detail

    def test_missing_install_warns(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        self._source(tmp_path, {"core.py": "value = 1\n"})
        doctor._installed_package = lambda: None
        assert doctor.check_wheel(tmp_path).status == "warn"

    def test_matching_install_is_ok(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        self._source(tmp_path, {"core.py": "value = 1\n"})
        installed = tmp_path / "site-packages" / "dfs"
        (installed / "core.py").parent.mkdir(parents=True)
        (installed / "core.py").write_text("value = 1\n", encoding="utf-8")
        finding = doctor.check_wheel(tmp_path, installed=installed)
        assert finding.status == "ok"
        assert "matches the source" in finding.detail

    def test_changed_file_warns_and_names_it(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        self._source(tmp_path, {"core.py": "value = 2\n"})
        installed = tmp_path / "site-packages" / "dfs"
        (installed / "core.py").parent.mkdir(parents=True)
        (installed / "core.py").write_text("value = 1\n", encoding="utf-8")
        finding = doctor.check_wheel(tmp_path, installed=installed)
        assert finding.status == "warn"
        assert "core.py" in finding.detail

    def test_file_missing_from_the_install_warns(self, tmp_path: pathlib.Path) -> None:
        doctor = _load_doctor()
        self._source(tmp_path, {"core.py": "value = 1\n", "new_module.py": "x = 1\n"})
        installed = tmp_path / "site-packages" / "dfs"
        (installed / "core.py").parent.mkdir(parents=True)
        (installed / "core.py").write_text("value = 1\n", encoding="utf-8")
        finding = doctor.check_wheel(tmp_path, installed=installed)
        assert finding.status == "warn"
        assert "missing" in finding.detail
        assert "new_module.py" in finding.detail


def test_render_counts_and_fails_loudly() -> None:
    doctor = _load_doctor()
    findings = [
        doctor.Finding("ok", "workspace", "here"),
        doctor.Finding("warn", "dist", "old"),
        doctor.Finding("fail", "guard:docs", "broken"),
    ]
    rendered = doctor.render(findings)
    assert "1 ok, 1 warn, 1 fail" in rendered
    assert "[fail] guard:docs" in rendered


def test_the_real_tree_reports_no_failures(capsys) -> None:
    doctor = _load_doctor()
    assert doctor.main(["--root", str(ROOT)]) == 0
    output = capsys.readouterr().out
    for label in ("workspace", "python", "git", "rust", "guard:docs", "guard:skills"):
        assert label in output
