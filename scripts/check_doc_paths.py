"""Fail when a document cites a file or a line that is not there.

Every report, track spec and skill in this repository cites paths: "the fix is
in `dfs/core/case.py`", "see `conductor/tool_use_rules.md:56`". When a refactor
moves a file those citations rot silently — the prose still reads as verified.

This is the floor, deliberately not the ceiling. It answers "does the path
exist, and is the line inside the file?" It cannot answer "is that line about
what the sentence claims", which is why rule 5 of
`conductor/tool_use_rules.md` still tells a reader to look at the line itself.

Scope, chosen to keep the signal honest:

* **Living documentation only** — `README.md`, `AGENTS.md`, `docs/`,
  `conductor/*.md` and active `conductor/tracks/`. `CHANGELOG.md`, the scan
  reports and `conductor/archive/` are history: a citation to a file that was
  deleted after the entry was written was true when written, and rewriting it
  would falsify the record.
* **Local-only and runtime paths are skipped** — `.scratch/`, `dist/`,
  `.freebuff/`, `dfs.toml` and friends are not in a clean checkout, so CI could
  never verify them.
* **Illustrations are skipped** — a candidate must have either a first segment
  that exists at the repository root or be one of :data:`ROOT_FILES`, and a
  missing target is only reported when it carries a known file extension. That
  is what keeps `billing/close_day.py` in a template and
  `module.function` in prose out of the report. The trade is explicit: a typo
  in the first segment looks like an illustration and is not caught.
* **Elisions are skipped** — a token containing `...` names no exact path.

Usage::

    python scripts/check_doc_paths.py             # report and exit 0/1
    python scripts/check_doc_paths.py --root DIR  # check another tree (tests)
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from collections.abc import Iterator, Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Documents making claims about the current tree.
DOC_GLOBS = (
    "README.md",
    "AGENTS.md",
    "docs/**/*.md",
    "conductor/*.md",
    "conductor/tracks/**/*.md",
)

#: A backticked token: a repo-relative path, optionally with `:12`, `:L12` or
#: `:12-14`.
CANDIDATE = re.compile(
    r"`(?P<path>[A-Za-z0-9_.\-/]+?)(?::L?(?P<first>\d+)(?:-?L?(?P<last>\d+))?)?`"
)

#: Root files worth checking even though they carry no slash.
ROOT_FILES = frozenset(
    {
        ".gitattributes",
        ".gitignore",
        "AGENTS.md",
        "CHANGELOG.md",
        "Cargo.toml",
        "LICENSE",
        "README.md",
        "clippy.toml",
        "deny.toml",
        "maturin.toml",
        "pyproject.toml",
        "rust-toolchain.toml",
        "rustfmt.toml",
        "uv.lock",
    }
)

#: Trees that only exist on a working machine, never in a clean checkout.
LOCAL_ONLY_PREFIXES = (
    ".freebuff/",
    ".scratch/",
    ".venv/",
    "build/",
    "dist/",
    "target/",
    "KokertechDFS/.git/",
)

#: Files the operator creates at runtime. Documented as such, so not a defect.
RUNTIME_ONLY = frozenset({"dfs.toml"})

#: Extensions that make a missing path a defect rather than a symbol in prose.
KNOWN_EXTENSIONS = frozenset(
    {
        "bat",
        "cfg",
        "cmd",
        "cs",
        "css",
        "csv",
        "db",
        "dll",
        "exe",
        "html",
        "ini",
        "js",
        "json",
        "jsx",
        "lock",
        "md",
        "mjs",
        "pcap",
        "pcapng",
        "pdf",
        "png",
        "ps1",
        "psd1",
        "psm1",
        "py",
        "pyd",
        "rs",
        "sh",
        "sqlite",
        "svg",
        "spec",
        "toml",
        "ts",
        "tsx",
        "txt",
        "whl",
        "xml",
        "yaml",
        "yml",
        "zip",
    }
)


def _iter_documents(root: pathlib.Path) -> Iterator[pathlib.Path]:
    seen: set[pathlib.Path] = set()
    for pattern in DOC_GLOBS:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and path not in seen:
                seen.add(path)
                yield path


def _line_count(path: pathlib.Path) -> int:
    return len(path.read_text(encoding="utf-8", errors="replace").splitlines())


def _suffix(path: str) -> str:
    last = path.rstrip("/").rsplit("/", 1)[-1]
    return last.rsplit(".", 1)[-1].lower() if "." in last else ""


def check_root(root: pathlib.Path) -> list[str]:
    """Return one problem per broken citation. Empty means clean."""
    root = root.resolve()
    problems: list[str] = []
    checked = 0

    for document in _iter_documents(root):
        text = document.read_text(encoding="utf-8", errors="replace")
        where = document.relative_to(root).as_posix()
        for match in CANDIDATE.finditer(text):
            cited = match.group("path").rstrip(".")
            if cited.startswith("./"):
                cited = cited[2:]
            if not cited or "..." in cited or cited.startswith(("/", "http")):
                continue
            if any(cited.startswith(prefix) for prefix in LOCAL_ONLY_PREFIXES):
                continue
            if cited in RUNTIME_ONLY:
                continue
            if "/" not in cited:
                if cited not in ROOT_FILES:
                    continue
            elif not (root / cited.split("/", 1)[0]).exists():
                continue

            target = root / cited
            if not target.exists():
                if _suffix(cited) in KNOWN_EXTENSIONS:
                    checked += 1
                    problems.append(f"{where}: {cited} does not exist")
                continue

            checked += 1
            first = match.group("first")
            if first is None or target.is_dir():
                continue
            total = _line_count(target)
            last = int(match.group("last") or first)
            if int(first) < 1 or last > total:
                problems.append(f"{where}: {cited}:{first} is outside the file ({total} line(s))")

    if checked == 0:
        problems.append("checked 0 citations — the guard measured nothing")

    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    problems = check_root(args.root)
    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} document citation problem(s)")
        return 1
    print("document citations: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
