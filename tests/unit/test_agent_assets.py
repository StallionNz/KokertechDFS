"""The skills are instructions an agent obeys, so a broken one is a silent bug.

`.agents/skills/*/SKILL.md` is loaded verbatim at runtime. Nothing checked it:
a skill could ship a `name:` that disagrees with its directory, an empty
description (so it is never selected), or a pointer to `references/foo.md` that
does not exist — and the only symptom would be an agent quietly doing the wrong
thing, or refusing to load the skill at all.

These tests pin the guard: a clean tree passes, and each way a skill can rot is
reported by name. The last test is the vacuity check — the real repository has
to pass it, or the guard is measuring nothing.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check_agent_assets.py"

#: `.agents/` is gitignored, so a clean checkout has no skills to check.
NO_SKILLS = not (ROOT / ".agents" / "skills").is_dir()


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_agent_assets", CHECKER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GOOD_SKILL = """---
name: alpha
description: A skill whose description is long enough to be selected by a model.
---

# Alpha

Read `references/method.md` before acting.
"""

METHOD = "# Method\n\nDo the thing.\n"


def _make_skill(root: pathlib.Path, name: str = "alpha", body: str = GOOD_SKILL) -> pathlib.Path:
    skill_dir = root / ".agents" / "skills" / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(body, encoding="utf-8", newline="\n")
    return skill_dir


def test_clean_tree_passes(tmp_path: pathlib.Path) -> None:
    skill_dir = _make_skill(tmp_path)
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(METHOD, encoding="utf-8")

    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_missing_reference_is_reported(tmp_path: pathlib.Path) -> None:
    _make_skill(tmp_path)
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("references/method.md" in problem for problem in problems), problems


def test_name_mismatch_is_reported(tmp_path: pathlib.Path) -> None:
    _make_skill(tmp_path, name="alpha", body=GOOD_SKILL.replace("name: alpha", "name: beta"))
    (tmp_path / ".agents" / "skills" / "alpha" / "references").mkdir()
    (tmp_path / ".agents" / "skills" / "alpha" / "references" / "method.md").write_text(
        METHOD, encoding="utf-8"
    )
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("beta" in problem and "alpha" in problem for problem in problems), problems


def test_empty_description_is_reported(tmp_path: pathlib.Path) -> None:
    body = GOOD_SKILL.replace(
        "description: A skill whose description is long enough to be selected by a model.",
        "description: >",
    )
    skill_dir = _make_skill(tmp_path, body=body)
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(METHOD, encoding="utf-8")
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("description" in problem for problem in problems), problems


def test_unreferenced_support_file_is_allowed(tmp_path: pathlib.Path) -> None:
    """Vendored skills ship eval fixtures the model is never told to read."""
    skill_dir = _make_skill(tmp_path)
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(METHOD, encoding="utf-8")
    (skill_dir / "references" / "unused.md").write_text("# Unused\n", encoding="utf-8")
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_plugin_script_reference_is_not_checked(tmp_path: pathlib.Path) -> None:
    """`scripts/…` belongs to the host plugin, not to the skill bundle."""
    body = GOOD_SKILL.replace(
        "Read `references/method.md` before acting.",
        "Shell out to `scripts/build_run_plan.py` under the plugin root.",
    )
    _make_skill(tmp_path, body=body)
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


def test_no_skills_at_all_fails_closed(tmp_path: pathlib.Path) -> None:
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert problems, "an empty skills tree must not read as a pass"


LONG_SENTENCE = (
    "Every finding needs a concrete case that names the input and the wrong "
    "result it produces, because a worry without a case is not a finding."
)


def test_copied_method_sentence_is_reported(tmp_path: pathlib.Path) -> None:
    body = GOOD_SKILL + f"\n{LONG_SENTENCE}\n"
    skill_dir = _make_skill(tmp_path, body=body)
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(
        f"# Method\n\n{LONG_SENTENCE}\n", encoding="utf-8"
    )
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("repeats method.md" in problem for problem in problems), problems


def test_rewrapped_method_sentence_is_still_reported(tmp_path: pathlib.Path) -> None:
    wrapped = LONG_SENTENCE.replace(" that names", "\nthat names")
    body = GOOD_SKILL + f"\n{wrapped}\n"
    skill_dir = _make_skill(tmp_path, body=body)
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(
        f"# Method\n\n{LONG_SENTENCE}\n", encoding="utf-8"
    )
    checker = _load_checker()

    problems = checker.check_root(tmp_path)

    assert any("repeats method.md" in problem for problem in problems), problems


def test_short_shared_label_is_allowed(tmp_path: pathlib.Path) -> None:
    label = "## Output"
    skill_dir = _make_skill(tmp_path, body=GOOD_SKILL + f"\n{label}\n")
    (skill_dir / "references").mkdir()
    (skill_dir / "references" / "method.md").write_text(
        f"# Method\n\n{label}\n\nDo the thing.\n", encoding="utf-8"
    )
    checker = _load_checker()

    assert checker.check_root(tmp_path) == []


@pytest.mark.skipif(NO_SKILLS, reason=".agents/ is gitignored; no skills in a clean checkout")
def test_the_real_repository_passes() -> None:
    checker = _load_checker()

    assert checker.check_root(ROOT) == []
