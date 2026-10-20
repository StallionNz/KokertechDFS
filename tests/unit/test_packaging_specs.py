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
