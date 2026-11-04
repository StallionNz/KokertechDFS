"""One command that answers "where am I?" at the start of a session.

A fresh agent spends its first rounds rediscovering things that are cheap to
print: which interpreter is running, whether the Rust toolchain is there,
whether the shipped bundle predates the native extension, what the last commit
was, whether the tree is dirty, and whether the two documentation guards still
pass. Each is a round-trip; together they are the slowest part of starting work.

The default run is deliberately fast: no imports of the product, no pytest
collection. ``--full`` adds the two expensive facts (does the native extension
import, do the test markers actually bound a run).

Exit status is ``1`` if any check fails, ``0`` otherwise — warnings are
expected on a working machine and do not fail a run.

Usage::

    python scripts/agent_doctor.py
    python scripts/agent_doctor.py --full
    python scripts/agent_doctor.py --root DIR   # another tree (tests)
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = pathlib.Path(__file__).resolve().parent

#: The declared floor in pyproject.toml. The venv is 3.14 today.
PYTHON_FLOOR = (3, 12)

#: Rebuild the bundle when it is more than this far behind the extension.
STALE_AFTER_SECONDS = 60 * 60

Runner = Callable[[Sequence[str]], tuple[int, str]]


@dataclass(frozen=True)
class Finding:
    """One line of the doctor report."""

    status: str
    label: str
    detail: str


def _run(command: Sequence[str], cwd: pathlib.Path, timeout: float = 10.0) -> tuple[int, str]:
    try:
        done = subprocess.run(
            list(command), cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)
    return done.returncode, (done.stdout + done.stderr).strip()


def check_python(
    repo: pathlib.Path,
    prefix: str = sys.prefix,
    executable: str = sys.executable,
    version: tuple[int, int, int] | None = None,
) -> Finding:
    version = version or tuple(sys.version_info[:3])
    expected = (repo / ".venv").resolve()
    active = pathlib.Path(prefix).resolve()
    where = f"{pathlib.Path(executable).name} {version[0]}.{version[1]}.{version[2]}"
    if active != expected:
        return Finding(
            "warn",
            "python",
            f"{where} — not the project venv ({expected}); use ./.venv/Scripts/python.exe",
        )
    if version[:2] < PYTHON_FLOOR:
        return Finding("fail", "python", f"{where} — below the declared floor {PYTHON_FLOOR}")
    return Finding("ok", "python", f"{where} (project venv)")


def check_git(repo: pathlib.Path, runner: Runner | None = None) -> Finding:
    run = runner or (lambda command: _run(command, repo))
    code, head = run(["git", "rev-parse", "--short", "HEAD"])
    if code != 0:
        return Finding("fail", "git", f"not a git repository: {head}")
    _, branch = run(["git", "branch", "--show-current"])
    _, subject = run(["git", "log", "-1", "--format=%s"])
    code, status = run(["git", "status", "--porcelain"])
    dirty = len([line for line in status.splitlines() if line.strip()])
    where = f"{branch or 'detached'} {head} {subject[:60]}"
    if dirty:
        return Finding("warn", "git", f"{where} — {dirty} uncommitted file(s)")
    return Finding("ok", "git", f"{where} — clean")


def check_rust(repo: pathlib.Path) -> Finding:
    cargo = shutil.which("cargo")
    if cargo is None:
        return Finding("warn", "rust", "cargo not on PATH — Rust changes cannot be verified")
    code, version = _run([cargo, "--version"], repo, timeout=15.0)
    if code != 0:
        return Finding("warn", "rust", f"cargo failed to run: {version}")
    return Finding("ok", "rust", version)


def check_dist(repo: pathlib.Path) -> Finding:
    bundle = repo / "dist" / "kokertechdfs" / "KokertechDFS.exe"
    extension = next(iter(sorted((repo / "dfs").glob("dfs_core*.pyd"))), None)
    if not bundle.is_file():
        return Finding(
            "warn", "dist", "no built GUI bundle — run the PyInstaller spec before shipping"
        )
    if (
        extension is not None
        and extension.stat().st_mtime > bundle.stat().st_mtime + STALE_AFTER_SECONDS
    ):
        return Finding(
            "warn",
            "dist",
            "bundle is older than dfs_core.pyd — rebuild, it ships a stale extension",
        )
    age_days = (time.time() - bundle.stat().st_mtime) / 86400
    return Finding("ok", "dist", f"bundle present, {age_days:.1f} day(s) old")


def check_guards(repo: pathlib.Path, runner: Runner | None = None) -> list[Finding]:
    run = runner or (lambda command: _run(command, repo, timeout=60.0))
    findings: list[Finding] = []
    for label, script in (
        ("docs", SCRIPTS / "check_doc_paths.py"),
        ("skills", SCRIPTS / "check_agent_assets.py"),
        ("tracks", SCRIPTS / "check_track_registry.py"),
    ):
        code, output = run([sys.executable, str(script), "--root", str(repo)])
        first = output.splitlines()[0] if output else "no output"
        if code == 0:
            findings.append(Finding("ok", f"guard:{label}", first))
        elif "no skill directories" in output:
            findings.append(
                Finding(
                    "warn",
                    f"guard:{label}",
                    "no skills in this tree (gitignored or clean checkout)",
                )
            )
        else:
            findings.append(Finding("fail", f"guard:{label}", first))
    return findings


def _installed_package() -> pathlib.Path | None:
    """Where `import dfs` would load the package from, without importing it."""
    spec = importlib.util.find_spec("dfs")
    if spec is None or spec.origin is None:
        return None
    return pathlib.Path(spec.origin).resolve().parent


def _digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_wheel(repo: pathlib.Path, installed: pathlib.Path | None = None) -> Finding:
    """Compare the source package with the copy an import would actually load.

    The question this answers is "am I testing what I am editing?". A source-tree
    checkout normally resolves to itself, which is fine and reported as such; a
    stale wheel, a `pip install .` from last week, or a second copy on the path
    is exactly the drift that makes a local run disagree with the shipped exe.
    """
    resolved = installed if installed is not None else _installed_package()
    source = (repo / "dfs").resolve()
    if resolved is None:
        return Finding("warn", "wheel", "the dfs package is not importable in this environment")
    resolved = resolved.resolve()
    if resolved == source:
        return Finding("ok", "wheel", "running from the source tree (nothing installed to drift)")

    source_files = {
        path.relative_to(source): path
        for path in source.rglob("*.py")
        if "__pycache__" not in path.parts
    }
    missing = [relative for relative in sorted(source_files) if not (resolved / relative).is_file()]
    changed = [
        relative
        for relative, path in sorted(source_files.items())
        if (resolved / relative).is_file() and _digest(path) != _digest(resolved / relative)
    ]
    if not missing and not changed:
        return Finding(
            "ok", "wheel", f"installed package matches the source ({len(source_files)} files)"
        )

    examples = ", ".join(str(relative) for relative in (missing + changed)[:3])
    if missing:
        return Finding(
            "warn",
            "wheel",
            f"installed package is missing {len(missing)} source file(s) — {examples}",
        )
    return Finding("warn", "wheel", f"{len(changed)} file(s) differ from the source — {examples}")


def check_native(repo: pathlib.Path) -> Finding:
    code, output = _run(
        [sys.executable, "-c", "import dfs.dfs_core as m; print(m.__file__)"], repo, timeout=60.0
    )
    if code != 0:
        return Finding(
            "fail", "native", f"dfs_core import failed: {output.splitlines()[-1] if output else ''}"
        )
    return Finding("ok", "native", output.splitlines()[-1] if output else "imported")


def check_markers(repo: pathlib.Path, runner: Runner | None = None) -> Finding:
    run = runner or (lambda command: _run(command, repo, timeout=120.0))
    code, output = run(
        [sys.executable, "-m", "pytest", "tests/gui", "-m", "not gui", "--collect-only", "-q"]
    )
    if code == 5:
        return Finding("ok", "markers", "the gui marker is a real boundary (nothing collected)")
    return Finding("fail", "markers", f'`-m "not gui"` still collects tests (exit {code})')


def collect(repo: pathlib.Path, full: bool = False) -> list[Finding]:
    findings = [
        Finding("ok", "workspace", str(repo)),
        check_python(repo),
        check_git(repo),
        check_rust(repo),
        check_dist(repo),
        *check_guards(repo),
    ]
    if full:
        findings.append(check_native(repo))
        findings.append(check_wheel(repo))
        findings.append(check_markers(repo))
    return findings


def render(findings: Sequence[Finding]) -> str:
    width = max(len(finding.label) for finding in findings)
    lines = [
        f"[{finding.status:<4}] {finding.label:<{width}}  {finding.detail}" for finding in findings
    ]
    failed = sum(1 for finding in findings if finding.status == "fail")
    warned = sum(1 for finding in findings if finding.status == "warn")
    ok = len(findings) - failed - warned
    lines.append(f"\n{ok} ok, {warned} warn, {failed} fail")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    parser.add_argument(
        "--full", action="store_true", help="also import the extension and probe markers"
    )
    args = parser.parse_args(argv)

    findings = collect(args.root.resolve(), full=args.full)
    print(render(findings))
    return 1 if any(finding.status == "fail" for finding in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
