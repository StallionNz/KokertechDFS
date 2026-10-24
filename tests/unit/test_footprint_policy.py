"""The footprint budget has to be enforced by something, not just documented."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import zipfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load_policy():
    """Load scripts/check_footprint.py the way the CLI runs it."""
    path = REPO_ROOT / "scripts" / "check_footprint.py"
    spec = importlib.util.spec_from_file_location("check_footprint", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_footprint"] = module
    spec.loader.exec_module(module)
    return module


policy = _load_policy()


def test_the_current_tree_is_within_the_budget() -> None:
    measurement = policy.measure()

    assert measurement["source_bytes"] <= policy.MAX_SOURCE_BYTES
    assert measurement["oversize"] == []


def test_every_local_only_path_is_still_declared_in_gitignore() -> None:
    """A path removed from a working tree must not come back on a fresh checkout."""
    assert policy.missing_gitignore_entries() == []


def test_the_rulebook_is_shipped_source_not_ignored_state() -> None:
    """AGENTS.md is the file agents and contributors are told to read first.

    It sat in ``.gitignore`` inside a block copied from another project's
    Node/frontend layout, so a fresh clone arrived without it while
    ``conductor/workflow.md`` went on pointing at it.
    """
    assert policy.gitignored_source_entries() == []


def test_the_delivered_bundle_is_measured(tmp_path) -> None:
    """The source budget excludes ``dist``, so the shipped bundle needs its own."""
    bundle = tmp_path / "kokertechdfs"
    (bundle / "_internal").mkdir(parents=True)
    (bundle / "dfs.exe").write_bytes(b"x" * 10)
    (bundle / "_internal" / "lib.dll").write_bytes(b"y" * 40)

    assert policy.bundle_footprint(bundle) == 50


def test_an_unbuilt_bundle_is_not_measured_as_zero(tmp_path) -> None:
    """A measurement that did not happen must not read as a pass."""
    assert policy.bundle_footprint(tmp_path / "absent") is None
    assert policy.bundle_problems(None) == []


def test_an_oversized_bundle_fails_the_budget(monkeypatch, tmp_path) -> None:
    bundle = tmp_path / "kokertechdfs"
    bundle.mkdir()
    (bundle / "dfs.exe").write_bytes(b"x" * 2048)
    monkeypatch.setattr(policy, "MAX_BUNDLE_BYTES", 100)

    problems = policy.bundle_problems(policy.bundle_footprint(bundle))

    assert len(problems) == 1
    assert "delivered bundle" in problems[0]
    assert "ceiling" in problems[0]


def test_build_output_is_excluded_and_source_is_not() -> None:
    excluded = (
        "dfs/dfs_core.pdb",
        "dfs/dfs_core.pyd",
        "target/debug/deps/libdfs_core.rlib",
        ".scratch/pre-merge-backup/merge-backup.tar.gz",
        ".venv/Lib/site-packages/x.py",
        "build/kokertechdfs/warn-x.txt",
        ".claude/skills/x.md",
        "logs/run.log",
        # Local state, not source: a coverage database is a couple of MiB and
        # used to count against the per-file budget.
        ".coverage",
        ".coverage.JDK.1234.XyZ9",
        "coverage.xml",
        # Audit-run scratch: the sweep writes `_audit`/`_audit2` and leaves its
        # logs beside the tables. The reports are tracked under conductor/audits/.
        "_audit/sweep.json",
        "_audit2/digest.md",
        "_audit2/suite.log",
    )
    for relative in excluded:
        assert policy.is_local_only(pathlib.PurePath(relative)), relative

    shipped = (
        "dfs/core/acquisition.py",
        "docs/USER_MANUAL.md",
        "conductor/tracks.md",
        ".github/workflows/ci.yml",
        "dfs/modules/runtime/_bridge/java-bridge-preamble.js",
        ".gitattributes",
    )
    for relative in shipped:
        assert not policy.is_local_only(pathlib.PurePath(relative)), relative


def test_the_budget_is_a_real_budget() -> None:
    assert policy.MAX_SOURCE_FILE_BYTES < policy.MAX_SOURCE_BYTES
    assert policy.MAX_SOURCE_FILE_BYTES > 0
    # The one standing exception must be a path in the source tree, not a wildcard.
    for allowed in policy.OVERSIZE_ALLOWLIST:
        assert (REPO_ROOT / allowed).is_file(), allowed


def test_artifact_check_catches_a_symbol_file_and_passes_a_clean_wheel(
    tmp_path: pathlib.Path,
) -> None:
    dirty = tmp_path / "dfs-1.1.0-py3-none-any.whl"
    with zipfile.ZipFile(dirty, "w") as archive:
        archive.writestr("dfs/__init__.py", "")
        archive.writestr("dfs/dfs_core.pdb", "symbols")
    clean = tmp_path / "clean-1.0-py3-none-any.whl"
    with zipfile.ZipFile(clean, "w") as archive:
        archive.writestr("dfs/__init__.py", "")
        archive.writestr("dfs/dfs_core.pyd", "extension")

    violations = policy.artifact_violations([dirty])
    assert violations, "a wheel carrying a .pdb must be reported"

    assert policy.artifact_violations([clean]) == []
    assert policy.artifact_violations([tmp_path / "absent.whl"]) == []


def test_the_cli_fails_closed_when_it_inspects_nothing(tmp_path: pathlib.Path, capsys) -> None:
    """A gate that inspects zero artifacts must not exit 0 (scan F-13).

    ``artifact_violations`` keeps its contract that an absent path yields no
    violations; the command is what has to distinguish "clean" from "never
    looked", because CI pointing at a renamed ``dist/`` used to report success.
    """
    clean = tmp_path / "clean-1.0-py3-none-any.whl"
    with zipfile.ZipFile(clean, "w") as archive:
        archive.writestr("dfs/__init__.py", "")
    empty = tmp_path / "empty"
    empty.mkdir()

    assert policy.main(["--check", "--check-artifacts", str(tmp_path / "absent")]) == 2
    absent_error = capsys.readouterr().err
    assert "inspected 0 artifacts" in absent_error
    assert "absent" in absent_error

    assert policy.main(["--check", "--check-artifacts", str(empty)]) == 2
    assert "inspected 0 artifacts" in capsys.readouterr().err

    # The zero-input case is an invocation error, not a footprint finding, so
    # it must fail even without --check: no flag may turn it into a pass.
    assert policy.main(["--check-artifacts", str(tmp_path / "absent")]) == 2
    assert "inspected 0 artifacts" in capsys.readouterr().err

    assert policy.main(["--check", "--check-artifacts", str(clean)]) == 0
    assert "No local-only content" in capsys.readouterr().out


def test_the_measurement_does_not_walk_local_only_trees(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """The walk must prune before descending, not filter after enumerating.

    ``source_files()`` used to ``rglob`` the whole repository and drop local-only
    paths afterwards, so every measurement paid for the 700 MiB of ``.venv``,
    ``.venv-312``, ``target`` and ``build`` that sat beside the source: 54 s per
    walk, and the four walks in this module crossed the configured 120 s per-test
    timeout and failed the suite.
    """
    (tmp_path / "dfs").mkdir()
    (tmp_path / "dfs" / "engine.py").write_text("", encoding="utf-8")
    for tree_name in (".venv", "target", ".git", "build"):
        tree = tmp_path / tree_name
        tree.mkdir()
        (tree / "generated.py").write_text("", encoding="utf-8")
        (tree / "deps").mkdir()
        (tree / "deps" / "deep.rlib").write_text("", encoding="utf-8")

    listed: list[pathlib.Path] = []
    real_scandir = os.scandir

    def recording_scandir(path=""):
        listed.append(pathlib.Path(str(path)))
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", recording_scandir)
    monkeypatch.setattr(policy, "REPO_ROOT", tmp_path)
    found = sorted(path.relative_to(tmp_path).as_posix() for path in policy.source_files())

    assert found == ["dfs/engine.py"]
    # A vacuous pass here would mean the walk never listed anything at all.
    assert listed, "the walk listed no directory, so this proves nothing"
    descended = [
        path
        for path in listed
        if any(part in {".venv", "target", ".git", "build"} for part in path.parts)
    ]
    assert descended == [], f"walked into local-only trees: {descended}"
