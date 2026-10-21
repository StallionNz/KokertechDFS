"""A lookup is only useful if it neither misses nor invents matches.

`scripts/which_tests.py` exists to replace the two bad choices — run everything,
or guess one file. These tests pin the three ways it can be wrong: missing an
import written in another form (`from pkg import name`, a package import, an
`import x.y`), inventing a match from a shared substring, and claiming to know
anything when there is no test at all.
"""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOOKUP = ROOT / "scripts" / "which_tests.py"


def _load_lookup():
    spec = importlib.util.spec_from_file_location("which_tests", LOOKUP)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tree(tmp_path: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
    for relative, content in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return tmp_path


class TestModuleNames:
    def test_file_gives_only_its_own_module(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        target = _tree(tmp_path, {"dfs/core/_case_store.py": ""}) / "dfs/core/_case_store.py"
        assert lookup.module_names(target, tmp_path) == ["dfs.core._case_store"]

    def test_package_init_drops_the_init(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        target = _tree(tmp_path, {"dfs/core/__init__.py": ""}) / "dfs/core/__init__.py"
        assert lookup.module_names(target, tmp_path) == ["dfs.core"]

    def test_package_directory_names_the_package(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        target = _tree(tmp_path, {"dfs/core/__init__.py": ""}) / "dfs" / "core"
        assert lookup.module_names(target, tmp_path) == ["dfs.core"]


class TestMatching:
    def test_from_import_matches(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        _tree(
            tmp_path,
            {
                "engine/core.py": "",
                "tests/test_core.py": "from engine.core import thing\n",
            },
        )
        matches = lookup.tests_covering(tmp_path / "engine" / "core.py", tmp_path)
        assert [relative for relative, _ in matches] == ["tests/test_core.py"]
        assert matches[0][1] == "imports"

    def test_plain_import_of_the_module_matches(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        _tree(
            tmp_path,
            {
                "engine/deep/store.py": "",
                "tests/test_store.py": "import engine.deep.store\n",
            },
        )
        assert lookup.tests_covering(tmp_path / "engine" / "deep" / "store.py", tmp_path)

    def test_unrelated_import_does_not_match(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        _tree(
            tmp_path,
            {
                "engine/core.py": "",
                "tests/test_elsewhere.py": "from other.mod import x\n",
            },
        )
        assert lookup.tests_covering(tmp_path / "engine" / "core.py", tmp_path) == []

    def test_shared_substring_is_not_a_match(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        _tree(
            tmp_path,
            {
                "engine/core.py": "",
                "tests/test_encore.py": "from unrelated.pkg import y\n",
            },
        )
        assert lookup.tests_covering(tmp_path / "engine" / "core.py", tmp_path) == []

    def test_naming_convention_is_reported_as_such(self, tmp_path: pathlib.Path) -> None:
        lookup = _load_lookup()
        _tree(
            tmp_path,
            {
                "engine/widgets.py": "",
                "tests/test_widgets_suite.py": "import something_else\n",
            },
        )
        matches = lookup.tests_covering(tmp_path / "engine" / "widgets.py", tmp_path)
        assert matches == [("tests/test_widgets_suite.py", "name")]

    def test_no_tests_says_so(self, tmp_path: pathlib.Path, capsys) -> None:
        lookup = _load_lookup()
        _tree(tmp_path, {"engine/core.py": "", "tests/test_nothing.py": "import x\n"})
        exit_code = lookup.main(["engine/core.py", "--root", str(tmp_path)])
        output = capsys.readouterr().out
        assert exit_code == 0
        assert "no test imports it" in output
