"""Fail when the track registry's counts no longer match the plans.

`conductor/tracks.md` states, per set, how many tracks are not started, awaiting
manual verification, implemented or archived. Those numbers were written by hand,
and on 2026-11-05 two of the three 2026-scan headings disagreed with their plans:
the 2026-10-31 set read "7 open of 8" while five of its plans had landed, and the
advisory set was listed as open work with every box ticked.

A plan's checkboxes are the record of what has landed — a ticked box names the
test that pins it — so every count in a heading is derivable from the plan it
counts. This guard derives them and compares.

What it checks, for each `###` section under `## Active Tracks`:

* **The heading carries machine-checkable claims** of the form
  `<n> not started`, `<n> awaiting manual verification`, `<n> implemented`,
  `<n> open of <total>`, `<n> archived` or `none archived`, after the em dash.
  A heading with no claims is a failure, not a skip: a set added in prose would
  otherwise escape the check entirely.
* **Each claim matches the plans.** A plan is `not started` with no box ticked,
  `awaiting manual verification` when every unticked box is a Conductor manual
  checkpoint, `implemented` when every box is ticked, and `in progress`
  otherwise. The bucket claims must also cover every row in the section, so a
  heading cannot understate a set by naming only some of it.
* **`open` never absorbs a track that only awaits a human.** "7 open of 8" was
  arithmetically true on 2026-11-05 while five of those seven plans had landed
  and carried only their manual checkpoint, which is how the stale heading read
  as fine. A row whose only unticked box is a Conductor checkpoint must be
  counted as `awaiting manual verification`, and a row with every box ticked
  belongs in Archived Tracks; either under an `open of` heading is a failure.
* **The archived count comes from `## Archived Tracks`.** A row is attributed to
  a set by provenance: the archived subsection's title must name the active
  section's title (`### Archived 2026-11-03 (2026-10-31 scan, F-1/F-4)` counts
  for `### 2026-10-31 scan — …`). A claim with no section naming the set fails,
  which is the prompt to tag the provenance rather than to trust the number.
* **The registry and the trees agree** — in both directions. Every directory in
  `conductor/tracks/` has a row, every row points at a directory that exists,
  and only the plans the registry names have to exist.

Deliberately not checked:

* **`open of <total>`'s total.** It is the source audit's or scan's set size, not
  a number the plans know; it is range-checked (`>=` the open count) and left as
  a human read against the source document.
* **The intro prose's totals** ("sixty-nine tracks were scaffolded", "seven
  remain open"). Parsing number words buys nothing a reader cannot see, and a
  false pass there would be worse than the omission. The section headings, which
  is where the counts were wrong, are covered.
* **Whether a ticked box's named test exists.** That is what the plan's own
  verification line is for; `check_doc_paths.py` covers the paths.

It fails closed: a registry with no checkable section is an error, not a pass.

Usage::

    python scripts/check_track_registry.py             # report and exit 0/1
    python scripts/check_track_registry.py --root DIR  # check another tree (tests)
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from collections.abc import Sequence
from typing import NamedTuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

REGISTRY = pathlib.PurePosixPath("conductor/tracks.md")
TRACKS = pathlib.PurePosixPath("conductor/tracks")
ARCHIVE = pathlib.PurePosixPath("conductor/archive")

ACTIVE_MARKER = "## Active Tracks"
ARCHIVED_MARKER = "## Archived Tracks"

#: A section heading. The em dash separates the set's name from its counts.
SECTION = re.compile(r"^### (?P<title>.+?)\s*$")

#: A track row: a Markdown link into the active tree or the archive.
ROW = re.compile(r"\]\(\./(?P<kind>tracks|archive)/(?P<slug>[A-Za-z0-9_.\-]+)/\)")

#: A checklist item in a plan.
BOX = re.compile(r"^\s*-\s*\[(?P<mark>[ xX])\]\s*(?P<text>.*)$")

#: The checkpoint the Conductor workflow reserves for a human. Its unticked state
#: means "the code landed, nobody watched it", which is what the registry's
#: `awaiting manual verification` count means.
MANUAL = "User Manual Verification"

#: `<n> not started`, `<n> awaiting manual verification`, `<n> implemented`,
#: `<n> open of <total>`, `<n> archived`, and the literal `none archived`.
CLAIM = re.compile(
    r"^(?:(?P<count>\d+)\s+(?P<kind>open of|not started|awaiting manual verification"
    r"|implemented|archived)(?:\s+(?P<total>\d+))?|none archived)$"
)

#: The states a plan can be in, named as the registry names them.
MANUAL_BUCKET = "awaiting manual verification"
BUCKETS = ("not started", MANUAL_BUCKET, "implemented")


class PlanState(NamedTuple):
    """What a plan's checkboxes say, without interpreting its prose."""

    total: int
    checked: int
    manual_open: int

    @property
    def state(self) -> str:
        if self.total == 0:
            return "empty"
        if self.checked == self.total:
            return "implemented"
        if self.checked == 0:
            return "not started"
        if self.manual_open == self.total - self.checked:
            return MANUAL_BUCKET
        return "in progress"

    @property
    def open(self) -> bool:
        return self.checked < self.total


def _read_plan(path: pathlib.Path) -> PlanState | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    total = checked = manual_open = 0
    for line in text.splitlines():
        match = BOX.match(line)
        if match is None:
            continue
        total += 1
        if match.group("mark").strip():
            checked += 1
        elif MANUAL in match.group("text"):
            manual_open += 1
    return PlanState(total=total, checked=checked, manual_open=manual_open)


def _read_sections(lines: Sequence[str]) -> list[tuple[str, list[tuple[str, str]]]]:
    """Group a block of the registry into (heading, rows) pairs."""
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    for line in lines:
        heading = SECTION.match(line)
        if heading is not None:
            sections.append((heading.group("title"), []))
            continue
        if not sections:
            continue
        sections[-1][1].extend((row.group("kind"), row.group("slug")) for row in ROW.finditer(line))
    return sections


def _split_heading(title: str) -> tuple[str, list[str]]:
    """Return the set's own name and the claims after the em dash, if any."""
    name, separator, tail = title.partition("—")
    if not separator:
        return title.strip(), []
    return name.strip(), [part.strip() for part in tail.split(",") if part.strip()]


def _parse_claims(title: str, claims: Sequence[str]) -> tuple[dict[str, int], list[str]]:
    """Return the claimed counts by kind, plus one problem per unreadable claim."""
    counted: dict[str, int] = {}
    problems: list[str] = []
    for claim in claims:
        match = CLAIM.match(claim)
        if match is None:
            problems.append(
                f"{REGISTRY}: section '{title}' has a claim this guard cannot read: "
                f"'{claim}' (use '<n> not started', '<n> awaiting manual verification', "
                "'<n> implemented', '<n> open of <total>' or '<n> archived')"
            )
            continue
        if match.group("count") is None:
            counted["archived"] = 0
            continue
        kind = match.group("kind")
        counted[kind] = int(match.group("count"))
        if kind == "open of" and match.group("total") is None:
            problems.append(
                f"{REGISTRY}: section '{title}' claims '{claim}' without the set's total, "
                "as 'open of <total>'"
            )
    return counted, problems


def _check_active_section(
    root: pathlib.Path,
    title: str,
    rows: Sequence[tuple[str, str]],
    archived: Sequence[tuple[str, list[tuple[str, str]]]],
) -> tuple[list[str], int]:
    """Return the problems for one active section and the number of claims checked."""
    problems: list[str] = []
    name, claims = _split_heading(title)
    if not claims:
        return [
            f"{REGISTRY}: section '{title}' carries no machine-checkable counts, so a "
            "stale number in it cannot fail — add them after an em dash, e.g. "
            "'— 2 not started, 5 awaiting manual verification'"
        ], 0

    counted, claim_problems = _parse_claims(title, claims)
    problems.extend(claim_problems)

    states: dict[str, PlanState] = {}
    for kind, slug in rows:
        if kind != "tracks":
            continue
        plan = _read_plan(root / TRACKS / slug / "plan.md")
        if plan is None:
            problems.append(
                f"{REGISTRY}: section '{title}' lists '{slug}', which has no "
                f"{TRACKS.as_posix()}/{slug}/plan.md — its state cannot be recomputed"
            )
            continue
        if plan.state == "empty":
            problems.append(
                f"{REGISTRY}: section '{title}' lists '{slug}', whose plan has no "
                "checkbox — the registry's counts are derived from checkboxes, so the "
                "plan must carry the tasks"
            )
            continue
        states[slug] = plan

    open_slugs = [slug for slug, plan in states.items() if plan.open]
    by_state: dict[str, list[str]] = {bucket: [] for bucket in BUCKETS}
    for slug, plan in states.items():
        if plan.state in by_state:
            by_state[plan.state].append(slug)

    for bucket in BUCKETS:
        if bucket not in counted:
            continue
        if counted[bucket] != len(by_state[bucket]):
            actual = ", ".join(f"{slug} is {states[slug].state}" for slug in sorted(states))
            problems.append(
                f"{REGISTRY}: section '{title}' says {counted[bucket]} {bucket}, the "
                f"plans say {len(by_state[bucket])}" + (f" — {actual}" if actual else "")
            )

    if any(bucket in counted for bucket in BUCKETS):
        covered = sum(counted[bucket] for bucket in BUCKETS if bucket in counted)
        if covered != len(states):
            problems.append(
                f"{REGISTRY}: section '{title}' names {covered} of its {len(states)} "
                "track(s) by state — a set's counts must account for every row, or a "
                "row can go stale while the heading still adds up"
            )

    if "open of" in counted:
        if counted["open of"] != len(open_slugs):
            problems.append(
                f"{REGISTRY}: section '{title}' says {counted['open of']} open, the "
                f"plans say {len(open_slugs)} with a box still unticked"
            )
        closed = sorted(set(states) - set(open_slugs))
        if closed:
            problems.append(
                f"{REGISTRY}: section '{title}' lists {', '.join(closed)} as open work, "
                "but every box in that plan is ticked — move it to Archived Tracks"
            )
        manual_only = sorted(slug for slug, plan in states.items() if plan.state == MANUAL_BUCKET)
        if manual_only:
            problems.append(
                f"{REGISTRY}: section '{title}' counts {', '.join(manual_only)} as open, "
                "but every implementation box there is ticked — say how many await "
                f"manual verification ('{len(manual_only)} {MANUAL_BUCKET}') instead of "
                "folding them into 'open'"
            )

    if "archived" in counted:
        naming = [
            section
            for archived_title, archived_rows in archived
            if name and name in archived_title
            for section in [archived_rows]
        ]
        rows_in_archive = sum(len(section) for section in naming)
        if counted["archived"] != rows_in_archive:
            where = (
                ""
                if naming
                else (
                    f" and no '## Archived Tracks' section names '{name}', so the claim "
                    "cannot be recomputed"
                )
            )
            problems.append(
                f"{REGISTRY}: section '{title}' says {counted['archived']} archived, "
                f"that archive section holds {rows_in_archive}{where}"
            )

    return problems, len(counted)


def check_root(root: pathlib.Path) -> list[str]:
    """Return one problem per stale count or unregistered track. Empty means clean."""
    root = root.resolve()
    registry = root / REGISTRY
    if not registry.is_file():
        return [f"{REGISTRY} does not exist — the registry cannot be checked"]

    lines = registry.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        archived_at = lines.index(ARCHIVED_MARKER)
    except ValueError:
        return [f"{REGISTRY}: no '{ARCHIVED_MARKER}' heading — nothing to attribute to"]

    active = _read_sections(lines[:archived_at])
    archived = _read_sections(lines[archived_at:])
    if not active:
        return [
            f"{REGISTRY}: no '### <set>' section under '{ACTIVE_MARKER}' — the "
            "guard measured nothing"
        ]

    problems: list[str] = []
    claims_checked = 0
    for title, rows in active:
        section_problems, checked = _check_active_section(root, title, rows, archived)
        problems.extend(section_problems)
        claims_checked += checked

    listed = {slug: (kind, title) for title, rows in [*active, *archived] for kind, slug in rows}
    seen: set[str] = set()
    for _title, rows in [*active, *archived]:
        for _kind, slug in rows:
            if slug in seen:
                problems.append(f"{REGISTRY}: '{slug}' is listed more than once")
            seen.add(slug)

    for slug, (kind, title) in listed.items():
        tree = TRACKS if kind == "tracks" else ARCHIVE
        if not (root / tree / slug).is_dir():
            problems.append(
                f"{REGISTRY}: section '{title}' links to {tree.as_posix()}/{slug}/, "
                "which does not exist"
            )

    directories = (
        sorted(path.name for path in (root / TRACKS).iterdir() if path.is_dir())
        if (root / TRACKS).is_dir()
        else []
    )
    for slug in directories:
        if slug not in listed:
            problems.append(
                f"{REGISTRY}: {TRACKS.as_posix()}/{slug}/ is registered nowhere, so the "
                f"next session cannot see the track — add its row to '{ACTIVE_MARKER}'"
            )

    if claims_checked == 0:
        problems.append("checked 0 section counts — the guard measured nothing")

    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    problems = check_root(args.root)
    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} track registry problem(s)")
        return 1

    root = args.root.resolve()
    active = len([p for p in (root / TRACKS).iterdir() if p.is_dir()])
    archived = len([p for p in (root / ARCHIVE).iterdir() if p.is_dir()])
    print(f"track registry: {active} active, {archived} archived, counts agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
