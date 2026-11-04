"""The registry's counts are claims, and nothing recomputed them.

`conductor/tracks.md` says how many tracks of each set are not started, awaiting
manual verification, implemented or archived. Those numbers were maintained by
hand, and on 2026-11-05 two of them were stale: the 2026-10-31 set read
"7 open of 8" while five of its plans had landed, and the advisory set was
listed as open with every box ticked.

A plan's checkboxes are the record of what has landed, so the counts are
mechanically derivable from them. This guard derives them and fails when a
heading disagrees — and fails on a heading it cannot read, so a set added in
prose cannot escape the check by having no numbers in it.
"""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check_track_registry.py"

#: The four plan states the registry's headings name, in the checklist syntax
#: the plans actually use.
TASKS = {
    "not started": "- [ ] Task: write the red test\n",
    "awaiting manual verification": (
        "- [x] Task: write the red test\n"
        "- [ ] Task: Conductor - User Manual Verification 'Phase' (Protocol in workflow.md)\n"
    ),
    "implemented": (
        "- [x] Task: write the red test\n"
        "- [x] Task: Conductor - User Manual Verification 'Phase' (Protocol in workflow.md)\n"
    ),
    "in progress": "- [x] Task: one\n- [ ] Task: two\n",
}


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_track_registry", CHECKER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _registry(heading: str, slugs: list[str], archived: str = "") -> str:
    rows = "".join(
        f"| F-{index} | [Track](./tracks/{slug}/) | bugfix |\n"
        for index, slug in enumerate(slugs, start=1)
    )
    return (
        "# Project Tracks\n\n"
        "## Active Tracks\n\n"
        f"{heading}\n\n"
        "| Finding | Track | Type |\n|---|---|---|\n"
        f"{rows}\n"
        "---\n\n"
        "## Archived Tracks\n\n"
        f"{archived}"
    )


def _make_repo(
    tmp_path: pathlib.Path,
    registry: str,
    plans: dict[str, str] | None = None,
    archived_slugs: list[str] | None = None,
) -> pathlib.Path:
    conductor = tmp_path / "conductor"
    (conductor / "tracks").mkdir(parents=True)
    (conductor / "archive").mkdir()
    for slug, plan in (plans or {}).items():
        directory = conductor / "tracks" / slug
        directory.mkdir()
        (directory / "plan.md").write_text(plan, encoding="utf-8")
    for slug in archived_slugs or []:
        (conductor / "archive" / slug).mkdir()
    (conductor / "tracks.md").write_text(registry, encoding="utf-8")
    return tmp_path


def test_matching_bucket_counts_pass(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha — 1 not started, 1 implemented", ["one", "two"]),
        {"one": TASKS["not started"], "two": TASKS["implemented"]},
    )

    assert _load_checker().check_root(tmp_path) == []


def test_a_stale_bucket_count_fails(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha — 2 not started", ["one", "two"]),
        {"one": TASKS["not started"], "two": TASKS["implemented"]},
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("2 not started" in problem and "1" in problem for problem in problems), problems


def test_a_plan_awaiting_manual_verification_is_not_implemented(
    tmp_path: pathlib.Path,
) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha — 1 implemented", ["one"]),
        {"one": TASKS["awaiting manual verification"]},
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("awaiting manual verification" in problem for problem in problems), problems


def test_an_open_count_does_not_absorb_a_manual_checkpoint(
    tmp_path: pathlib.Path,
) -> None:
    """The 2026-11-05 staleness: "7 open of 8" while five plans had landed."""
    _make_repo(
        tmp_path,
        _registry("### alpha — 2 open of 2", ["one", "two"]),
        {
            "one": TASKS["awaiting manual verification"],
            "two": TASKS["not started"],
        },
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("awaiting manual verification" in problem for problem in problems), problems


def test_a_track_directory_without_a_row_is_reported(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha — 0 not started", []),
        {"forgotten": TASKS["not started"]},
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("forgotten" in problem for problem in problems), problems


def test_a_row_without_a_directory_is_reported(tmp_path: pathlib.Path) -> None:
    _make_repo(tmp_path, _registry("### alpha — 0 not started", ["gone"]), {})

    problems = _load_checker().check_root(tmp_path)

    assert any("gone" in problem for problem in problems), problems


def test_a_heading_without_counts_is_reported(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha section", ["one"]),
        {"one": TASKS["not started"]},
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("alpha section" in problem for problem in problems), problems


def test_a_plan_without_checkboxes_is_reported(tmp_path: pathlib.Path) -> None:
    _make_repo(
        tmp_path,
        _registry("### alpha — 0 not started", ["one"]),
        {"one": "# Plan\n\nNo tasks were written here.\n"},
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("checkbox" in problem for problem in problems), problems


def test_the_archived_count_reads_the_archive_section(tmp_path: pathlib.Path) -> None:
    archived = (
        "### Archived 2026-03-05 (alpha, A-9)\n\n"
        "| Finding | Track | Type |\n|---|---|---|\n"
        "| A-9 | [Landed](./archive/nine/) | bugfix |\n"
    )
    _make_repo(
        tmp_path,
        _registry("### alpha — 0 archived, 1 not started", ["one"], archived),
        {"one": TASKS["not started"]},
        ["nine"],
    )

    problems = _load_checker().check_root(tmp_path)

    assert any("archived" in problem and "1" in problem for problem in problems), problems


def test_the_real_registry_passes() -> None:
    checker = _load_checker()

    assert checker.check_root(ROOT) == []
