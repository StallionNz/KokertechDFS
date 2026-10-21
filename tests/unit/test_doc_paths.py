"""A path in a document is a claim, and nothing checked it.

Reports and track specs cite files (`dfs/core/case.py`), line numbers
(`conductor/tool_use_rules.md:56`) and directories. When a refactor moves a
file, those citations rot silently: the prose still reads as verified, and rule
5 of `conductor/tool_use_rules.md` exists precisely because a check that only
counts lines cannot tell you the line says what you claimed.

This guard checks the floor: every repo-qualified path cited in Markdown exists,
and every cited line number is inside the file. It deliberately does not judge
whether the cited line is *about* the claim — that stays a human read.

Candidates are limited to tokens whose first segment exists at the repository
root, or one of a small set of root files, so illustrative examples such as
`billing/close_day.py` in a skill template are not reported.
"""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check_doc_paths.py"

DOC = """# Example

The engine lives in `engine/core.py`, starting at `engine/core.py:2`.
A citation beyond the end is `engine/core.py:99`.
A missing file is `engine/gone.py`.
An illustrative path is `billing/close_day.py`.
A root file is `pyproject.toml`.
"""


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_doc_paths", CHECKER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_repo(tmp_path: pathlib.Path, doc: str = DOC) -> pathlib.Path:
    (tmp_path / "engine" / "core").mkdir(parents=True)
    (tmp_path / "engine" / "core.py").write_text("one\ntwo\nthree\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "note.md").write_text(doc, encoding="utf-8")
    return tmp_path


def test_existing_paths_and_in_range_lines_pass(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path, "# Fine\n\nSee `engine/core.py:2` and `pyproject.toml`.\n")
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_missing_file_is_reported_by_name(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path)
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("engine/gone.py" in problem for problem in problems), problems


def test_line_past_end_of_file_is_reported(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path)
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("engine/core.py:99" in problem for problem in problems), problems


def test_unknown_first_segment_is_not_a_candidate(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path)
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert not any("close_day.py" in problem for problem in problems), problems


def test_a_document_without_citations_is_not_a_pass(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path, "# Empty\n\nNothing to cite here.\n")
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert problems, "a run that checked zero citations must not read as clean"


def test_history_and_archives_are_not_policed(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path)
    (tmp_path / "CHANGELOG.md").write_text("Removed `engine/retired.py`.\n", encoding="utf-8")
    archive = tmp_path / "conductor" / "archive" / "old_track"
    archive.mkdir(parents=True)
    (archive / "spec.md").write_text("Cited `engine/also_retired.py`.\n", encoding="utf-8")
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert not any("retired" in problem for problem in problems), problems


def test_local_only_and_runtime_paths_are_skipped(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path)
    (tmp_path / "dist").mkdir()
    doc = (
        "Engine `engine/core.py`. Dist `dist/app.exe`, config `dfs.toml`,\n"
        "elided `.agents/skills/x-.../`.\n"
    )
    (tmp_path / "docs" / "note.md").write_text(doc, encoding="utf-8")
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_symbol_in_prose_is_not_a_citation(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        "Calls `dfs/core/store.set_value` here; engine is `engine/core.py`.\n",
    )
    (tmp_path / "dfs" / "core").mkdir(parents=True)
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_the_real_repository_passes() -> None:
    checker = _load_checker()

    assert checker.check_root(ROOT) == []
