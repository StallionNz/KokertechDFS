"""The committed fuzz corpus is generated, and nothing checked that.

`AGENTS.md` rule 6 forbids hand-editing generated artifacts. Three already had a
``--check`` wired into CI: the module reference
(`scripts/gen_modules_reference.py`), the GUI field catalogue
(`scripts/gen_field_specs.py`) and the frida pin
(`scripts/pin_frida_bridge.py`). The seed corpus was the remaining one: the
generator could write it and ``dfs-core/tests/fuzz_corpus.rs`` replayed it, but
nothing proved the committed bytes were the ones the generator produces — so a
hand-edited seed would replay cleanly and quietly misstate where it came from.

These tests pin the committed corpus to a fresh build, and prove the guard is not
vacuous by drifting, deleting and adding a seed.
"""

from __future__ import annotations

import importlib.util
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts" / "gen_fuzz_corpus.py"
CORPUS = ROOT / "dfs-core" / "fuzz" / "corpus"


def _load_generator():
    """Import the generator script by path (``scripts/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_fuzz_corpus", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _copy_corpus(destination: pathlib.Path) -> pathlib.Path:
    """Copy the committed corpus so a test can drift it without touching the tree."""
    shutil.copytree(CORPUS, destination)
    return destination


class TestCommittedCorpus:
    """The committed seeds are exactly what the generator produces."""

    def test_generator_and_corpus_exist(self) -> None:
        assert GENERATOR.is_file()
        assert CORPUS.is_dir(), "the fuzz targets have nothing to start from"

    def test_committed_corpus_matches_a_fresh_generation(self) -> None:
        generator = _load_generator()
        problems = generator.check_corpora(generator.build())
        assert problems == [], "\n".join(problems)

    def test_check_mode_exits_zero_on_the_committed_corpus(self) -> None:
        generator = _load_generator()
        assert generator.main(["--check"]) == 0


class TestTheGuardIsNotVacuous:
    """Every way a seed can drift has to be reported by name."""

    def test_a_flipped_byte_is_reported(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        corpus = generator.build()
        root = _copy_corpus(tmp_path / "corpus")

        target = sorted(corpus)[0]
        name = sorted(corpus[target])[0]
        seed = root / target / name
        original = bytearray(seed.read_bytes())
        original[len(original) // 2] ^= 0xFF
        seed.write_bytes(bytes(original))

        problems = generator.check_corpora(corpus, root)
        assert any(
            "differs" in problem and f"{target}/{name}" in problem for problem in problems
        ), problems

    def test_a_deleted_seed_is_reported(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        corpus = generator.build()
        root = _copy_corpus(tmp_path / "corpus")

        target = sorted(corpus)[0]
        name = sorted(corpus[target])[0]
        (root / target / name).unlink()

        problems = generator.check_corpora(corpus, root)
        assert any(
            "missing" in problem and f"{target}/{name}" in problem for problem in problems
        ), problems

    def test_an_extra_seed_is_reported(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        corpus = generator.build()
        root = _copy_corpus(tmp_path / "corpus")

        target = sorted(corpus)[0]
        (root / target / "handwritten.bin").write_bytes(b"not generated")

        problems = generator.check_corpora(corpus, root)
        assert any("extra" in problem and "handwritten.bin" in problem for problem in problems), (
            problems
        )

    def test_check_mode_fails_on_drift_without_writing(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        root = _copy_corpus(tmp_path / "corpus")
        target = sorted(generator.build())[0]
        seed = root / target / sorted(p.name for p in (root / target).iterdir())[0]
        seed.write_bytes(b"drifted")

        drifted = seed.read_bytes()
        assert generator.main(["--check", "--root", str(root)]) == 1
        assert seed.read_bytes() == drifted, "a check must not rewrite the corpus"

    def test_check_mode_fails_when_the_corpus_root_is_absent(self, tmp_path: pathlib.Path) -> None:
        generator = _load_generator()
        assert generator.main(["--check", "--root", str(tmp_path / "absent")]) == 1
