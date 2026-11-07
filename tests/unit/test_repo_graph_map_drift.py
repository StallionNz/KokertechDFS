"""`docs/REPO_GRAPH_MAP.md` is generated, and a generated map nobody checks rots.

Rule 6 of `AGENTS.md` covers every generated artifact: change the source of truth
or record the recipe, and gate the result with `--check`. This one has the most
volatile source of the lot — the import graph of the tree itself, which moves on
almost every commit. A stale copy is worse than no map, because the document's
only value is being trusted while reading unfamiliar code: it would confidently
describe a layout the repository no longer has.

The generator also has no ``--out`` flag (the target is the module constant
``OUT``), so the drift cases below stage their own tree by reassigning ``ROOT``
and ``OUT`` together. That keeps them hermetic and fast: ``main`` walks ``ROOT``
for sources and prints the drifted path relative to it, so both constants have to
agree or the check raises instead of reporting drift.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts" / "gen_repo_graph_map.py"
MAP = ROOT / "docs" / "REPO_GRAPH_MAP.md"


def _load_generator():
    """Import the generator script by path (``scripts/`` is not a package).

    The module is registered in ``sys.modules`` before it executes: it defines
    ``@dataclass`` types, and ``dataclasses`` resolves a class's module through
    ``sys.modules[cls.__module__]`` while creating it. Without the registration
    the import dies with ``AttributeError: 'NoneType' object has no attribute
    '__dict__'`` rather than reporting anything about the map.
    """
    spec = importlib.util.spec_from_file_location("gen_repo_graph_map", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def generator():
    """One import for the whole module; the real-tree check is the slow part."""
    return _load_generator()


@pytest.fixture
def staged_tree(generator, tmp_path, monkeypatch):
    """A one-module tree with its own map target, isolated from the repository."""
    (tmp_path / "dfs").mkdir()
    (tmp_path / "dfs" / "__init__.py").write_text("", encoding="utf-8")
    target = tmp_path / "docs" / "REPO_GRAPH_MAP.md"
    monkeypatch.setattr(generator, "ROOT", tmp_path)
    monkeypatch.setattr(generator, "OUT", target)
    return target


class TestCommittedMapIsCurrent:
    """The committed document still describes this repository's import graph."""

    def test_generator_and_map_exist(self) -> None:
        assert GENERATOR.is_file()
        assert MAP.is_file(), "README and AGENTS.md point readers at this map"

    def test_committed_map_matches_a_fresh_generation(self, generator) -> None:
        assert generator.main(["--check"]) == 0, (
            "docs/REPO_GRAPH_MAP.md is stale; regenerate it with "
            "./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py"
        )


class TestCheckMode:
    """``--check`` is what CI runs; it must fail loudly and never write."""

    def test_check_fails_on_drift_without_rewriting(self, generator, staged_tree) -> None:
        drifted = "# hand-edited map\n\nThis is not what the generator produces.\n"
        staged_tree.parent.mkdir(parents=True, exist_ok=True)
        staged_tree.write_text(drifted, encoding="utf-8")

        assert generator.main(["--check"]) == 1
        assert staged_tree.read_text(encoding="utf-8") == drifted, "a check must not write"

    def test_check_fails_when_the_target_is_missing(self, generator, staged_tree) -> None:
        assert generator.main(["--check"]) == 1
        assert not staged_tree.exists(), "a check must not create the target"
