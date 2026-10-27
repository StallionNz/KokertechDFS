"""The PyInstaller specs must refuse to build without the documentation.

Both specs used to include `docs/` only `if os.path.isdir(DOCS_DIR)` and were
otherwise silent, so a frozen build could ship with every Help / F1 and
onboarding documentation link dead — which is exactly what happened (scan finding
F-1).

These tests exercise the guard code as it is written in each spec (extracted from
the file, not retyped) so the check cannot drift from the spec. PyInstaller itself
is not needed and `clean_dist` is never executed, because the spec's clean step
deletes `dist/`.
"""

from __future__ import annotations

import importlib.util
import os
import py_compile
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPECS = [ROOT / "packaging" / "dfs.spec", ROOT / "packaging" / "kokertechdfs.spec"]

GUARD_START = "REQUIRED_DOCS = ["
GUARD_END = (
    '        "Regenerate the module reference with scripts/gen_modules_reference.py."\n    )\n'
)

REQUIRED_DOCS = ("USER_MANUAL.md", "MODULES_REFERENCE.md")


def _extract_guard(spec: Path) -> str:
    """Return the docs-guard source block from a spec file verbatim."""
    text = spec.read_text(encoding="utf-8")
    start = text.index(GUARD_START)
    end = text.index(GUARD_END, start) + len(GUARD_END)
    return text[start:end]


def _run_guard(source: str, docs_dir: Path) -> None:
    """Execute the extracted guard against ``docs_dir``; raises on refusal."""
    namespace = {"os": os, "DOCS_DIR": str(docs_dir)}
    exec(compile(source, "<spec-guard>", "exec"), namespace)


@pytest.mark.parametrize("spec", SPECS, ids=lambda p: p.name)
class TestDocsGuard:
    def test_spec_compiles(self, spec: Path) -> None:
        py_compile.compile(str(spec), doraise=True)

    def test_guard_is_present_and_not_conditional(self, spec: Path) -> None:
        """The `if os.path.isdir(DOCS_DIR)` omission must be gone."""
        guard = _extract_guard(spec)
        assert "if not os.path.isdir(DOCS_DIR)" in guard
        assert "else []" not in guard
        for name in REQUIRED_DOCS:
            assert name in guard

    def test_raises_when_docs_directory_missing(self, spec: Path) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with pytest.raises(RuntimeError, match="documentation directory not found"):
                _run_guard(_extract_guard(spec), Path(tmp) / "absent")

    def test_raises_when_a_required_doc_is_missing(self, spec: Path) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp) / "docs"
            docs.mkdir()
            (docs / "MODULES_REFERENCE.md").write_text("x", encoding="utf-8")
            with pytest.raises(RuntimeError, match="required documentation missing"):
                _run_guard(_extract_guard(spec), docs)

    def test_passes_when_docs_are_complete(self, spec: Path) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp) / "docs"
            docs.mkdir()
            for name in REQUIRED_DOCS:
                (docs / name).write_text("x", encoding="utf-8")
            _run_guard(_extract_guard(spec), docs)

    def test_passes_against_this_repository(self, spec: Path) -> None:
        """The real `docs/` directory satisfies the guard."""
        _run_guard(_extract_guard(spec), ROOT / "docs")


def test_the_gui_package_declares_the_engine_it_imports() -> None:
    """A clean ``pip install kokertechdfs`` must bring the engine with it.

    The GUI imports ``dfs`` at module scope, so without the dependency the
    console script installed and then failed on its first import (REL-6).
    """
    import tomllib

    manifest = tomllib.loads((ROOT / "kokertechdfs" / "pyproject.toml").read_text(encoding="utf-8"))

    dependencies = manifest["project"]["dependencies"]
    assert any(dependency.startswith("dfs") for dependency in dependencies), dependencies


def test_the_gui_wheel_ships_every_package_in_the_tree() -> None:
    """The declared packages must be the ones on disk, because none are found.

    `kokertechdfs/pyproject.toml` sits *inside* the package it describes, so
    setuptools' discovery searches below the project root, finds no
    ``kokertechdfs`` directory there, and builds a wheel containing only the
    entry-point script. Installing it gave ``ModuleNotFoundError: No module
    named 'kokertechdfs'`` — the package was never in its own wheel. The
    packages are therefore listed explicitly, and this test is what keeps the
    list complete when a subpackage is added.
    """
    import tomllib

    manifest = tomllib.loads((ROOT / "kokertechdfs" / "pyproject.toml").read_text(encoding="utf-8"))
    tool = manifest["tool"]["setuptools"]

    assert tool["package-dir"] == {"kokertechdfs": "."}
    on_disk = {
        ".".join(path.parent.relative_to(ROOT).parts)
        for path in (ROOT / "kokertechdfs").rglob("__init__.py")
        if "build" not in path.parent.relative_to(ROOT).parts
    }
    assert set(tool["packages"]) == on_disk

    # The icons, logo and fonts are loaded by path at runtime, not imported.
    package_data = tool["package-data"]["kokertechdfs"]
    assert "resources/*" in package_data
    assert "resources/fonts/*" in package_data


def _load_clean_dist():
    """Import `packaging/clean_dist.py` by path; there is no package import."""
    module_spec = importlib.util.spec_from_file_location(
        "kokertechdfs_clean_dist_under_test", ROOT / "packaging" / "clean_dist.py"
    )
    assert module_spec is not None and module_spec.loader is not None
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def test_clean_dist_keeps_release_artifacts_beside_the_bundles(tmp_path: Path) -> None:
    """Only the bundle output is build output; a wheel is a release artifact."""
    dist = tmp_path / "dist"
    (dist / "kokertechdfs").mkdir(parents=True)
    (dist / "dfs").mkdir()
    wheel = dist / "dfs-1.2.0-py3-none-any.whl"
    wheel.write_text("wheel", encoding="utf-8")

    removed = _load_clean_dist().clean_dist(tmp_path, outputs=("kokertechdfs",))

    assert removed == [dist / "kokertechdfs"]
    assert not (dist / "kokertechdfs").exists()
    assert (dist / "dfs").exists()
    assert wheel.read_text(encoding="utf-8") == "wheel"


def test_clean_dist_removes_both_bundles_by_default(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "kokertechdfs").mkdir(parents=True)
    (dist / "dfs").mkdir()

    removed = _load_clean_dist().clean_dist(tmp_path)

    assert sorted(path.name for path in removed) == ["dfs", "kokertechdfs"]
    assert dist.is_dir()


def test_both_specs_bundle_the_lazy_cli_groups() -> None:
    """The root CLI imports its groups through importlib; analysis misses them."""
    for spec in SPECS:
        text = spec.read_text(encoding="utf-8")
        assert "from dfs_headless_cli.main import _LAZY_COMMANDS" in text, spec.name
        assert "*CLI_COMMAND_MODULES" in text, spec.name


def test_the_gui_spec_names_the_fix_when_the_engine_is_missing() -> None:
    text = (ROOT / "packaging" / "kokertechdfs.spec").read_text(encoding="utf-8")
    assert "cannot import dfs_headless_cli.main" in text
    assert "pip install -e ." in text


def test_the_rust_job_builds_with_the_committed_lockfile() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "cargo test --workspace --locked" in workflow
    assert "cargo clippy --workspace --all-targets --locked" in workflow


def test_the_coverage_floor_is_in_the_config() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "fail_under = 80" in text


def test_the_classifiers_cover_every_tested_python() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for version in ("3.12", "3.13", "3.14"):
        assert f'"Programming Language :: Python :: {version}"' in text
        assert f'"{version}"' in workflow
