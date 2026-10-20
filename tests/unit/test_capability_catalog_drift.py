"""``dfs_headless_cli/action_capability_catalog.py`` is generated, so guard it.

The catalogue is the Python projection of the one place a maturity claim is
written — ``dfs-tui/src/app/catalog/action_capabilities.rs``.  Before this
guard, the GUI module cards defaulted every non-exploit action to
"implemented-live" while the TUI and the reference document said "best-effort"
for the same id, and nothing compared them.
"""

from __future__ import annotations

import copy
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts" / "gen_capability_catalog.py"
CATALOG = ROOT / "dfs_headless_cli" / "action_capability_catalog.py"
RUST_TABLE = ROOT / "dfs-tui" / "src" / "app" / "catalog" / "action_capabilities.rs"


def _load_generator():
    """Import the generator by path (``scripts/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_capability_catalog", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestCapabilityCatalogue:
    def test_generator_catalog_and_source_exist(self) -> None:
        assert GENERATOR.is_file()
        assert CATALOG.is_file(), "the registry imports this catalogue"
        assert RUST_TABLE.is_file(), "the Rust table is the single source"

    def test_committed_catalog_matches_a_fresh_generation(self) -> None:
        generator = _load_generator()
        assert generator.compare(generator.build(), CATALOG) == []

    def test_check_mode_passes(self) -> None:
        generator = _load_generator()
        assert generator.main(["--check"]) == 0

    def test_the_guard_is_not_vacuous(self) -> None:
        """A changed status in the Rust table must be reported by action id."""
        generator = _load_generator()
        drifted = copy.deepcopy(generator.build())
        action_id = sorted(drifted)[0]
        drifted[action_id]["status"] = "experimental"

        problems = generator.compare(drifted, CATALOG)

        assert any("drift" in problem and action_id in problem for problem in problems), problems

    def test_check_fails_when_the_target_is_missing(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        assert generator.main(["--check", "--out", str(tmp_path / "absent.py")]) == 1

    def test_the_vocabulary_is_not_empty_and_matches_the_table(self) -> None:
        generator = _load_generator()
        table = generator.build()
        assert table, "the Rust table parsed to nothing"
        assert set(generator.vocabulary(table)) == {record["status"] for record in table.values()}
