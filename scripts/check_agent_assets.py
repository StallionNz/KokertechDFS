"""Fail when a skill's own bookkeeping no longer matches the file on disk.

Skills are instructions an agent obeys verbatim, so a broken one is a silent
bug: a `name:` that disagrees with its directory means the skill cannot be
loaded by name, an empty `description` means it is never selected, and a
pointer to `references/foo.md` that does not exist means the agent is told to
read nothing.

This guard is cheap and mechanical. For every `.agents/skills/*/SKILL.md` it
checks that:

1. frontmatter exists, its `name:` equals the directory name, and its
   `description:` is long enough to mean something;
2. every backticked `references/…`, `assets/…` or `../…` path resolves to a
   real file or directory inside the repository;
3. no sentence from a `references/*.md` file is repeated verbatim in any
   `SKILL.md`. Shared method belongs in the reference, and two copies drift:
   the per-change review and the whole-repo audit would start disagreeing
   about what counts as a finding, which is exactly what happened before the
   method was factored out.

Deliberately not checked:

* **`scripts/…` references** — a skill's scripts usually belong to the host
  plugin, not the skill bundle. `rust-review` points at
  `${RUST_REVIEW_PLUGIN_ROOT}/scripts/build_run_plan.py`, which is correct and
  absent here by design.
* **Unreferenced files inside a skill** — vendored skills ship eval fixtures and
  agent definitions that the model is never told to read. Policing those
  produces noise, and the failure that matters (a pointer to nothing) is caught
  directly by rule 2.

It fails closed: a tree with no skills is an error, not a pass.

Usage::

    python scripts/check_agent_assets.py             # report and exit 0/1
    python scripts/check_agent_assets.py --root DIR  # check another tree (tests)
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from collections.abc import Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS_RELATIVE = pathlib.Path(".agents") / "skills"

#: Shortest description worth selecting on. "A skill." is not a description.
MIN_DESCRIPTION_CHARS = 20

#: A backticked reference to a file shipped beside the skill, or to one in a
#: sibling skill. `scripts/` is excluded on purpose — see the module docstring.
RELATIVE_REF = re.compile(r"`((?:\.\./|references/|assets/)[^`\s]+)`")

#: A line counts as shared method when it is long enough to be a sentence rather
#: than a heading, a label or a separator.
MIN_SHARED_WORDS = 8
MIN_SHARED_CHARS = 40


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Return the leading YAML block as a flat mapping, plus the body.

    Only the shape a skill uses is parsed: `key: value` scalars and `key: >`
    folded blocks. A missing block yields an empty mapping, which the caller
    reports — importing a YAML parser for two fields would be heavier than the
    problem.
    """
    lines = text.splitlines()
    if len(lines) < 2 or lines[0].strip() != "---":
        return {}, text

    fields: dict[str, str] = {}
    current: str | None = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fields, "\n".join(lines[index + 1 :])
        if not line.strip():
            continue
        if line[0] in " \t" and current is not None:
            fields[current] = f"{fields[current]} {line.strip()}".strip()
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        if not key:
            continue
        current = key
        fields[key] = "" if value.strip() in {"", ">", "|"} else value.strip()
    return {}, text


def _iter_skills(root: pathlib.Path):
    skills_dir = root / SKILLS_RELATIVE
    if not skills_dir.is_dir():
        return
    for skill_dir in sorted(path for path in skills_dir.iterdir() if path.is_dir()):
        if (skill_dir / "SKILL.md").is_file():
            yield skill_dir


def check_root(root: pathlib.Path) -> list[str]:
    """Return one human-readable problem per defect. Empty means clean."""
    root = root.resolve()
    problems: list[str] = []
    skills = list(_iter_skills(root))
    if not skills:
        return [f"no skill directories with a SKILL.md under {root / SKILLS_RELATIVE}"]

    for skill_dir in skills:
        name = skill_dir.name
        path = skill_dir / "SKILL.md"
        text = path.read_text(encoding="utf-8", errors="replace")
        fields, body = _split_frontmatter(text)
        where = path.relative_to(root).as_posix()

        if not fields:
            problems.append(f"{where}: no frontmatter block")
        else:
            declared = fields.get("name", "")
            if declared != name:
                problems.append(f"{where}: name {declared!r} does not match directory {name!r}")
            description = fields.get("description", "")
            if len(description) < MIN_DESCRIPTION_CHARS:
                problems.append(f"{where}: description is missing or too short")

        for match in RELATIVE_REF.finditer(body):
            target = (skill_dir / match.group(1)).resolve()
            if not target.exists():
                problems.append(f"{where}: references missing {match.group(1)}")
            elif root not in target.parents and target != root:
                problems.append(f"{where}: reference escapes the repository: {match.group(1)}")

        problems.extend(_repeated_method_lines(skill_dir, skills, root))

    return problems


def _shared_sentences(text: str) -> set[str]:
    """Sentences long enough to be method text, with wrapping removed.

    Whitespace is collapsed first: the same sentence re-wrapped at a different
    column is the same duplication, and a line-based check would miss it.
    """
    prose = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    flat = " ".join(prose.split())
    sentences = re.split(r"(?<=[.!?]) ", flat)
    return {
        sentence
        for sentence in sentences
        if len(sentence) >= MIN_SHARED_CHARS and len(sentence.split()) >= MIN_SHARED_WORDS
    }


def _repeated_method_lines(
    skill_dir: pathlib.Path, skills: Sequence[pathlib.Path], root: pathlib.Path
) -> list[str]:
    """Report method text copied into any SKILL.md instead of referenced."""
    references = skill_dir / "references"
    if not references.is_dir():
        return []

    problems: list[str] = []
    for reference in sorted(references.glob("*.md")):
        shared = _shared_sentences(reference.read_text(encoding="utf-8", errors="replace"))
        if not shared:
            continue
        for other in skills:
            body = (other / "SKILL.md").read_text(encoding="utf-8", errors="replace")
            prose = "\n".join(
                line for line in body.splitlines() if not line.lstrip().startswith("#")
            )
            flat = " ".join(prose.split())
            for sentence in sorted(sentence for sentence in shared if sentence in flat):
                where = (other / "SKILL.md").relative_to(root).as_posix()
                problems.append(
                    f"{where}: repeats {reference.name} verbatim: {sentence[:70]}"
                    + ("…" if len(sentence) > 70 else "")
                )
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    problems = check_root(args.root)
    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} skill asset problem(s)")
        return 1
    print("skill assets: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
