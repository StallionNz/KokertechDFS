#!/usr/bin/env python3
"""Generate ``docs/REPO_GRAPH_MAP.md`` — a structural map of this repository.

The map answers three questions a reader cannot answer from a file listing:
who imports whom (area to area), which modules everything reaches for (fan-in),
and which import cycles exist today. It reads the tree, not a hand-written
inventory, so it cannot drift from the source.

What it reads
-------------
* every ``*.py`` under ``dfs/``, ``dfs_headless_cli/``, ``kokertechdfs/``,
  ``tests/`` and ``scripts/`` — parsed with :mod:`ast`, so imports inside
  functions and ``TYPE_CHECKING`` blocks are counted too
* every ``*.rs`` under ``dfs-core/`` and ``dfs-tui/`` — ``use crate::`` and
  ``use dfs_core::`` edges only, by regex; enough to place the crates and their
  busiest modules without a Rust toolchain
* ``pyproject.toml`` ``[project.scripts]`` and package ``__main__.py`` files for
  the entry points table

Local build output, vendored tooling and historical scan directories are not
source: ``.venv``, ``target``, ``build``, ``dist``, ``.scratch``, ``.agents``,
``_audit*`` and ``_xray_scan`` are skipped, and the skip list is printed in the
document so a reader knows what the map does not cover.

Usage
-----
    ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py           # write
    ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py --check   # verify (exit 1 on drift)

Stdlib only; the output is deterministic (sorted, no timestamps), so ``--check``
is a real gate rather than a diff of the clock.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "REPO_GRAPH_MAP.md"

GENERATED_NOTICE = (
    "<!-- GENERATED FILE — DO NOT EDIT BY HAND.\n"
    "     Source of truth: the tree itself (Python imports, Rust `use` edges).\n"
    "     Regenerate: ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py\n"
    "     Drift check: ./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py --check -->\n"
)

#: Directories that are build output, vendored tooling or historical scans.
SKIP_DIRS = {
    ".git",
    ".venv",
    ".venv-312",
    ".agents",
    ".scratch",
    "__pycache__",
    "build",
    "dist",
    "target",
    "node_modules",
    "kokertechdfs.egg-info",
    "dfs_core.egg-info",
}
SKIP_PREFIXES = ("_audit", "_xray_scan")

#: Top-level directories that are Python source for the map.
PY_ROOTS = ("dfs", "dfs_headless_cli", "kokertechdfs", "tests", "scripts")

#: The Python module that is actually the compiled Rust extension.
NATIVE_MODULE = "dfs.dfs_core"

#: Areas with fewer importing files than this are cut from the diagram only;
#: the full edge table below it keeps every edge.
DIAGRAM_MIN_WEIGHT = 2

RUST_CRATES = ("dfs-core", "dfs-tui")


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------


def _skip(rel: Path) -> bool:
    """True for a path the map does not treat as source."""
    return any(part in SKIP_DIRS or part.startswith(SKIP_PREFIXES) for part in rel.parts)


def python_files() -> list[Path]:
    """Every Python source file the map covers, sorted."""
    found: list[Path] = []
    for root in PY_ROOTS:
        base = ROOT / root
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if not _skip(path.relative_to(ROOT)):
                found.append(path)
    return found


def module_name(path: Path) -> str:
    """Dotted module name for a file; ``__init__.py`` names its package."""
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _counting_lines(path: Path) -> int:
    """Lines of code, ignoring blank lines and ``#``-only lines."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    return sum(
        1 for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")
    )


def _resolve_relative(path: Path, module: str | None, level: int) -> str | None:
    """Absolute module for a ``from ..x import y`` statement."""
    name = module_name(path)
    base = name.split(".") if path.name == "__init__.py" else name.split(".")[:-1]
    drop = level - 1
    if drop:
        if drop > len(base):
            return None
        base = base[: len(base) - drop]
    tail = module.split(".") if module else []
    resolved = ".".join(base + tail)
    return resolved or None


def _imported_modules(path: Path) -> set[str]:
    """Every module this file imports, as absolute dotted names."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
    except (OSError, SyntaxError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                target = _resolve_relative(path, node.module, node.level)
                if target:
                    found.add(target)
            elif node.module:
                found.add(node.module)
    return found


def _truncate_module(target: str, known: set[str]) -> str | None:
    """Longest prefix of ``target`` that is a real module in this repository."""
    parts = target.split(".")
    for end in range(len(parts), 0, -1):
        candidate = ".".join(parts[:end])
        if candidate in known:
            return candidate
    return None


@dataclass
class PyGraph:
    """Module-level import graph over this repository's own Python."""

    modules: dict[str, Path] = field(default_factory=dict)
    edges: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    unresolved: Counter[str] = field(default_factory=Counter)
    packages: set[str] = field(default_factory=set)

    def build(self, files: list[Path]) -> None:
        for path in files:
            name = module_name(path)
            self.modules[name] = path
            if path.name == "__init__.py":
                self.packages.add(name)
        known = set(self.modules)
        for name, path in self.modules.items():
            for target in sorted(_imported_modules(path)):
                if target == NATIVE_MODULE:
                    self.edges[name].add(NATIVE_MODULE)
                    continue
                resolved = _truncate_module(target, known)
                if resolved is None:
                    if target.split(".")[0] in PY_ROOTS:
                        self.unresolved[target] += 1
                    continue
                if resolved != name:
                    self.edges[name].add(resolved)


def area_of(module: str, packages: set[str]) -> str:
    """Fold a module name into the node it appears as in the map.

    A sub-package of ``dfs.modules`` is its own node; a lone module dropped
    directly in ``dfs/modules/`` is not, or the diagram grows a row per helper
    file while saying nothing about the shape of the tree.
    """
    if module == NATIVE_MODULE:
        return "dfs-core"
    parts = module.split(".")
    head = parts[0]
    if head == "dfs":
        if len(parts) > 2 and parts[1] == "modules" and ".".join(parts[:3]) in packages:
            return ".".join(parts[:3])
        if len(parts) > 1 and parts[1] == "core":
            return "dfs.core"
        return "dfs"
    if head == "dfs_headless_cli":
        if len(parts) > 1 and parts[1] in {"exploit", "actions"}:
            return "dfs_headless_cli." + parts[1]
        return "dfs_headless_cli"
    return head


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


def area_edges(graph: PyGraph) -> Counter[tuple[str, str]]:
    """Weighted area-to-area edges; the weight is distinct importing files."""
    weights: Counter[tuple[str, str]] = Counter()
    for source, targets in graph.edges.items():
        src_area = area_of(source, graph.packages)
        for target in targets:
            dst_area = area_of(target, graph.packages)
            if src_area != dst_area:
                weights[(src_area, dst_area)] += 1
    return weights


def fan_in(graph: PyGraph) -> list[tuple[str, int, list[str]]]:
    """Modules ranked by how many other files import them."""
    importers: dict[str, set[str]] = defaultdict(set)
    for source, targets in graph.edges.items():
        for target in targets:
            importers[target].add(source)
    ranked = sorted(
        ((mod, len(files), sorted(files)) for mod, files in importers.items()),
        key=lambda row: (-row[1], row[0]),
    )
    return ranked


def strongly_connected(graph: PyGraph) -> list[list[str]]:
    """Tarjan's SCCs, iteratively, keeping only components with a real cycle."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0

    for start in sorted(graph.modules):
        if start in index:
            continue
        work: list[tuple[str, int]] = [(start, 0)]
        while work:
            node, child_pos = work.pop()
            if child_pos == 0:
                index[node] = low[node] = counter
                counter += 1
                stack.append(node)
                on_stack.add(node)
            children = sorted(graph.edges.get(node, ()))
            advanced = False
            for pos in range(child_pos, len(children)):
                child = children[pos]
                if child not in graph.modules:
                    continue
                if child not in index:
                    work.append((node, pos + 1))
                    work.append((child, 0))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            if low[node] == index[node]:
                component: list[str] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                if len(component) > 1:
                    result.append(sorted(component))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return sorted(result, key=lambda comp: (-len(comp), comp[0]))


def rust_sources() -> dict[str, list[Path]]:
    """``crate -> .rs files`` for the Rust workspace members."""
    found: dict[str, list[Path]] = {}
    for crate in RUST_CRATES:
        base = ROOT / crate / "src"
        if base.is_dir():
            found[crate] = sorted(p for p in base.rglob("*.rs") if not _skip(p.relative_to(ROOT)))
    return found


def rust_cross_crate(files: dict[str, list[Path]]) -> Counter[tuple[str, str]]:
    """Crate-to-crate usage: files in one crate naming the other's modules."""
    weights: Counter[tuple[str, str]] = Counter()
    for crate, paths in files.items():
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for other in RUST_CRATES:
                if other == crate:
                    continue
                other_mod = other.replace("-", "_")
                if re.search(rf"\b{other_mod}::", text):
                    weights[(crate, other)] += 1
    return weights


def rust_declared_deps() -> list[tuple[str, str]]:
    """Workspace-internal path dependencies declared in each crate's manifest.

    Usage and declaration answer different questions: a crate can declare a
    dependency it never mentions in code, and — as this workspace does — the
    extension crate can depend on the TUI crate rather than the other way round.
    """
    declared: list[tuple[str, str]] = []
    for crate in RUST_CRATES:
        manifest = ROOT / crate / "Cargo.toml"
        if not manifest.is_file():
            continue
        text = manifest.read_text(encoding="utf-8", errors="replace")
        for name in re.findall(r"^\s*([\w-]+)\s*=\s*\{\s*path\s*=", text, re.MULTILINE):
            if name in RUST_CRATES and name != crate:
                declared.append((crate, name))
    return sorted(declared)


def rust_fan_in(paths: list[Path]) -> list[tuple[str, int]]:
    """Rust modules ranked by how many sibling files reach them with ``crate::``."""
    hits: Counter[str] = Counter()
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in re.finditer(r"\buse\s+crate::([A-Za-z_][A-Za-z0-9_]*)", text):
            hits[match.group(1)] += 1
    return sorted(hits.items(), key=lambda row: (-row[1], row[0]))


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _node_id(area: str) -> str:
    """Mermaid node id; the Rust crates keep their own prefix.

    ``dfs.core`` and ``dfs-core`` sanitise to the same id, which silently merges
    two unrelated areas into one node and rewrites real edges as self-loops.
    """
    prefix = "n_rust_" if area in RUST_CRATES else "n_"
    return prefix + re.sub(r"[^A-Za-z0-9_]", "_", area)


def _area_group(area: str) -> str:
    if area.startswith("dfs.modules") or area in {"dfs", "dfs.core"}:
        return "engine"
    if area.startswith("dfs_headless_cli"):
        return "cli"
    if area == "kokertechdfs":
        return "gui"
    if area in RUST_CRATES:
        return "native"
    return "harness"


GROUPS = {
    "engine": "Python engine (dfs/)",
    "cli": "Headless CLI (dfs_headless_cli/)",
    "gui": "Desktop GUI (kokertechdfs/)",
    "native": "Native + TUI (Rust)",
    "harness": "Tests and scripts",
}


def _mermaid(
    inventory: dict[str, tuple[int, int]],
    weights: Counter[tuple[str, str]],
    rust_weights: Counter[tuple[str, str]],
    declared: list[tuple[str, str]],
) -> list[str]:
    """The area diagram, grouped by layer, edges labelled with file counts.

    The Python threshold is a legibility filter, so it is never applied to the
    Rust edges: there are only a couple, and rounding their real weight up to the
    threshold would report a dependency twice the size it is.
    """
    lines = ["```mermaid", "flowchart LR"]
    edges = {pair: weight for pair, weight in weights.items() if weight >= DIAGRAM_MIN_WEIGHT}
    for (src, dst), weight in rust_weights.items():
        edges[(src, dst)] = weight
    for pair in declared:
        edges.setdefault(pair, 0)
    used = {area for edge in edges for area in edge} | {a for a in inventory if a in RUST_CRATES}
    for group, title in GROUPS.items():
        members = sorted(a for a in inventory if a in used and _area_group(a) == group)
        if not members:
            continue
        lines.append(f'  subgraph {group}["{title}"]')
        for area in members:
            files, loc = inventory[area]
            plural = "file" if files == 1 else "files"
            lines.append(f'    {_node_id(area)}["{area}<br/>{files} {plural} · {loc} lines"]')
        lines.append("  end")
    for (src, dst), weight in sorted(edges.items()):
        label = (
            f"{weight} {'file' if weight == 1 else 'files'}" if weight else "declared behind an API"
        )
        lines.append(f'  {_node_id(src)} -->|"{label}"| {_node_id(dst)}')
    lines.append("```")
    return lines


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def _crate_lib_kind(crate: str) -> str:
    """What a crate's ``lib.rs`` builds, read from its ``crate-type``."""
    manifest = ROOT / crate / "Cargo.toml"
    text = manifest.read_text(encoding="utf-8", errors="replace") if manifest.is_file() else ""
    types = re.search(r"^\s*crate-type\s*=\s*\[([^\]]*)\]", text, re.MULTILINE)
    if types and "cdylib" in types.group(1):
        return "native extension `dfs.dfs_core`"
    return "Rust library crate"


def _entry_points() -> list[list[str]]:
    """Where execution starts: console scripts, ``__main__`` modules, Rust bins."""
    rows: list[list[str]] = []
    pyproject = ROOT / "pyproject.toml"
    if pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8", errors="replace")
        section = re.search(
            r"^\[project\.scripts\]\s*$(.*?)(?=^\[|\Z)", text, re.MULTILINE | re.DOTALL
        )
        if section:
            for match in re.finditer(r'^([\w.-]+)\s*=\s*"([^"]+)"', section.group(1), re.MULTILINE):
                command, target = match.groups()
                rows.append([f"`{command}` (console script)", f"`{target}`"])
    for path in sorted(ROOT.glob("*/__main__.py")):
        if path.parent.name in SKIP_DIRS:
            continue
        rows.append(
            ["`python -m " + path.parent.name + "`", f"`{path.relative_to(ROOT).as_posix()}`"]
        )
    for crate in RUST_CRATES:
        for name in ("main.rs", "lib.rs"):
            path = ROOT / crate / "src" / name
            if path.is_file():
                kind = "binary" if name == "main.rs" else _crate_lib_kind(crate)
                rows.append([f"`{crate}` — {kind}", f"`{path.relative_to(ROOT).as_posix()}`"])
    return rows


def render(graph: PyGraph, files: list[Path]) -> str:
    """The whole document."""
    rust_files = rust_sources()
    rust_weights = rust_cross_crate(rust_files)
    declared = rust_declared_deps()

    inventory: dict[str, tuple[int, int]] = {}
    lines_by_area: Counter[str] = Counter()
    files_by_area: Counter[str] = Counter()
    for module in graph.modules:
        area = area_of(module, graph.packages)
        files_by_area[area] += 1
        lines_by_area[area] += _counting_lines(graph.modules[module])
    for crate, paths in rust_files.items():
        files_by_area[crate] = len(paths)
        lines_by_area[crate] = sum(_counting_lines(path) for path in paths)
    for area in files_by_area:
        inventory[area] = (files_by_area[area], lines_by_area[area])

    test_importers: Counter[str] = Counter()
    for source, targets in graph.edges.items():
        if area_of(source, graph.packages) != "tests":
            continue
        for area in {area_of(target, graph.packages) for target in targets}:
            test_importers[area] += 1

    weights = area_edges(graph)
    cycles = strongly_connected(graph)
    imports = fan_in(graph)

    total_files = len(graph.modules)
    total_lines = sum(_counting_lines(path) for path in graph.modules.values())
    rust_total = sum(len(paths) for paths in rust_files.values())
    rust_lines = sum(_counting_lines(p) for paths in rust_files.values() for p in paths)

    out: list[str] = [GENERATED_NOTICE, "# Repository Graph Map — Dfs", ""]
    out += [
        "Structural map of this repository, generated from the tree: Python imports parsed",
        "with `ast`, Rust `use` edges matched by regex. Counts are files and non-blank,",
        "non-comment lines.",
        "",
        f"- **Python**: {total_files} modules under `{'`, `'.join(PY_ROOTS)}` · {total_lines:,} lines",
        f"- **Rust**: {rust_total} files in `{'`, `'.join(RUST_CRATES)}` · {rust_lines:,} lines",
        f"- **Skipped** (build output, vendored tooling, historical scans): "
        f"`{'`, `'.join(sorted(SKIP_DIRS))}`, `_audit*`, `_xray_scan`",
        "",
        "## 1. Where things live",
        "",
    ]
    rows = [
        [
            f"`{area}`",
            f"{inventory[area][0]:,}",
            f"{inventory[area][1]:,}",
            f"{test_importers.get(area, 0):,}",
        ]
        for area in sorted(inventory, key=lambda a: (-inventory[a][1], a))
    ]
    out += _table(["Area", "Files", "Lines", "Test files importing it"], rows)
    out += [
        "",
        "## 2. Area dependency graph",
        "",
        f"Python edges are drawn at {DIAGRAM_MIN_WEIGHT}+ importing files; section 4 has every edge.",
        "An edge `A --> B` means a file in area A imports a module in area B. Rust edges are",
        "drawn in full — they are few, and a dependency behind an API is still a dependency.",
        "",
    ]
    out += _mermaid(inventory, weights, rust_weights, declared)
    out += ["", "## 3. Entry points", ""]
    out += _table(["Surface", "Where it starts"], _entry_points())
    out += ["", "## 4. Every area-to-area edge", ""]
    edge_rows = [
        [f"`{src}`", f"`{dst}`", f"{weight:,}"]
        for (src, dst), weight in sorted(weights.items(), key=lambda row: (-row[1], row[0]))
    ]
    out += _table(["From", "To", "Files"], edge_rows[:60])
    if len(edge_rows) > 60:
        out += ["", f"_{len(edge_rows) - 60} further edges with a lower file count are omitted._"]
    out += ["", "## 5. Fan-in: what everything reaches for", ""]
    fan_rows = [
        [
            f"`{module}`",
            f"{count:,}",
            ", ".join(f"`{imp}`" for imp in importers[:3])
            + (f" (+{len(importers) - 3})" if len(importers) > 3 else ""),
        ]
        for module, count, importers in imports[:20]
    ]
    out += _table(["Module", "Importing files", "Importing files (first 3)"], fan_rows)
    out += ["", "## 6. Import cycles", ""]
    if cycles:
        out += [
            f"{len(cycles)} strongly connected component(s) of more than one module. Each is a",
            "real cycle today: changing one member can break another at import time.",
            "",
        ]
        cycle_rows = []
        for component in cycles[:15]:
            shown = ", ".join(f"`{name}`" for name in component[:6])
            if len(component) > 6:
                shown += f" (+{len(component) - 6} more)"
            cycle_rows.append([f"{len(component):,}", shown])
        out += _table(["Size", "Members"], cycle_rows)
        if len(cycles) > 15:
            out += ["", f"_{len(cycles) - 15} smaller cycles omitted._"]
    else:
        out += ["No import cycle: every strongly connected component is a single module."]
    out += ["", "## 7. Rust crates", ""]
    rust_rows = []
    for crate in RUST_CRATES:
        paths = rust_files.get(crate, [])
        top = rust_fan_in(paths)[:4]
        rust_rows.append(
            [
                f"`{crate}`",
                f"{len(paths):,}",
                f"{sum(_counting_lines(p) for p in paths):,}",
                ", ".join(f"`{name}` ({count})" for name, count in top) or "—",
            ]
        )
    out += _table(["Crate", "Files", "Lines", "Most-reached modules (`use crate::…`)"], rust_rows)
    out += ["", "Declared crate dependencies (Cargo path deps):", ""]
    out += [f"- `{src}` depends on `{dst}`" for src, dst in declared] or [
        "- none: the crates are independent"
    ]
    out += ["", "Cross-crate usage (files naming the other crate's modules):", ""]
    out += [
        f"- `{src}` -> `{dst}`: {weight} {'file uses' if weight == 1 else 'files use'} "
        f"`{dst.replace('-', '_')}::`"
        for (src, dst), weight in sorted(rust_weights.items())
    ] or ["- none"]
    if graph.unresolved:
        out += ["", "## 8. Imports that name no module in the tree", ""]
        out += [
            "First-party import names that resolve to no file. Either a stale import or a",
            "name built at runtime; both are worth a look when touching that area.",
            "",
        ]
        out += _table(
            ["Import", "Files"],
            [[f"`{name}`", f"{count:,}"] for name, count in sorted(graph.unresolved.items())[:15]],
        )
    out += [
        "",
        "---",
        "",
        "Regenerate with `./.venv/Scripts/python.exe scripts/gen_repo_graph_map.py`;",
        "`--check` exits non-zero when this file is stale.",
        "",
    ]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify the document is current")
    args = parser.parse_args(argv)

    files = python_files()
    if not files:
        print("no Python sources found; run from the repository root", file=sys.stderr)
        return 2
    graph = PyGraph()
    graph.build(files)
    text = render(graph, files)

    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != text:
            print(f"{OUT.relative_to(ROOT)} is stale; regenerate it", file=sys.stderr)
            return 1
        print(f"{OUT.relative_to(ROOT)} is current")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
