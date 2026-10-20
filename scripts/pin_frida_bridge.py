"""Pin the provenance of the vendored frida bridge bundle (scan finding F-5).

`dfs/modules/runtime/_bridge/java-bridge-preamble.js` is a generated, vendored
frida-compiled bundle of the `frida-java-bridge` npm package. It ships inside the
Python package and there was no way to rebuild it: no build script, no
`package.json`, no lockfile for its input graph. A docstring describing where it
came from is not a build.

The report's resolution (§8.2) is **pin now, script later**: record the exact
fact of the committed artifact and the recipe to rebuild it, and add the Node
toolchain only when the bundle next needs updating. Building a Node toolchain for
a file that currently works costs more than the drift it would prevent, so this
script does not add one. What it does is make the artifact's identity checkable:

* ``--check`` (the default) fails when the bundle no longer matches what the
  provenance file records, so any change to a generated file is deliberate;
* ``--write`` records a new hash after a rebuild, and refuses to run without an
  explicit ``--version``, because an unversioned pin is what let this happen.

Usage::

    python scripts/pin_frida_bridge.py --check
    python scripts/pin_frida_bridge.py --write --version 5.2.0

``--check`` is spelled out so this artifact is guarded exactly like the other
generated files (``gen_modules_reference.py --check``, ``gen_field_specs.py
--check``, ``gen_capability_catalog.py --check``, ``gen_fuzz_corpus.py
--check``); it stays the default when no action is given, because the track plan
and the archive already document a bare invocation as the verification step.
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys
from collections.abc import Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BRIDGE_DIR = REPO_ROOT / "dfs" / "modules" / "runtime" / "_bridge"
ASSET = BRIDGE_DIR / "java-bridge-preamble.js"
PROVENANCE = BRIDGE_DIR / "java-bridge-preamble.provenance.txt"

#: Values a re-pin must state. ``upstream-version`` may be ``unknown`` only with a
#: note saying why, which is the state the committed bundle is in: it carries no
#: version string, so the version it was built from is not recoverable from it.
REQUIRED_FIELDS = (
    "asset",
    "sha256",
    "bytes",
    "lines",
    "upstream-package",
    "upstream-version",
    "build-recipe",
    "rebuild-trigger",
    "pinned-by",
)

NOTES = """\
# Notes
#
# Why the version is "unknown": the committed bundle carries no version string
# for frida-java-bridge, and no package.json or lockfile was ever committed
# beside it, so the release it was compiled from cannot be recovered from the
# file itself. The hash below is exact and checkable, which is what makes any
# change to this generated file deliberate; the next rebuild must state the
# version, and scripts/pin_frida_bridge.py refuses --write without one.
#
# Rebuild procedure (execute at the next update, which is also when the Node
# toolchain called for in the track becomes justified):
#
#   1. mkdir -p tools/frida-bridge && cd tools/frida-bridge
#   2. npm init -y
#   3. npm install --save-exact frida-java-bridge@<version> frida-compile
#      (commit the resulting package-lock.json; --save-exact is the point)
#   4. printf 'import Java from "frida-java-bridge";\\n' > index.js
#   5. npx frida-compile index.js -o java-bridge-preamble.js
#      (frida-compile bundles with esbuild; the committed file is esbuild output
#      with CRLF line endings, which step 5 must preserve)
#   6. mv java-bridge-preamble.js ../../../dfs/modules/runtime/_bridge/
#   7. python scripts/pin_frida_bridge.py --write --version <version>
#   8. cargo/uv build plus the test suite, then commit the bundle, the lockfile
#      and the updated provenance file together.
#
# Do not hand-edit the bundle (conductor/tool_use_rules.md rule 6): it is
# generated, and an edit here is invisible to the next rebuild.
"""


def fingerprint(path: pathlib.Path | None = None) -> dict[str, str]:
    """Return the hash, byte count and line count of the bundle.

    The path is resolved here rather than as a default argument: a default is
    bound when the function is defined, so a caller that redirects ``ASSET``
    (a test, or a future ``--asset`` flag) would otherwise be silently ignored.
    """
    data = (path or ASSET).read_bytes()
    text = data.decode("utf-8")
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": str(len(data)),
        "lines": str(text.count("\n") + (0 if text.endswith("\n") else 1)),
    }


def parse_provenance(path: pathlib.Path | None = None) -> dict[str, str]:
    """Return the recorded ``key: value`` fields, ignoring comments and blanks."""
    fields: dict[str, str] = {}
    for line in (path or PROVENANCE).read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, _, value = stripped.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def render(*, version: str, fields: dict[str, str]) -> str:
    """Render the provenance file with the pinned values and the standing notes."""
    header = (
        "# Provenance of java-bridge-preamble.js — generated file, do not hand-edit.\n"
        "# Regenerate the values with: python scripts/pin_frida_bridge.py --write --version <v>\n"
        "# Verify them with:          python scripts/pin_frida_bridge.py --check\n"
    )
    body = "".join(f"{key}: {fields[key]}\n" for key in REQUIRED_FIELDS if key in fields)
    return f"{header}{body}\n{NOTES}"


def mismatches(
    path: pathlib.Path | None = None, provenance: pathlib.Path | None = None
) -> list[str]:
    """Return the ways the bundle and the provenance file disagree."""
    recorded = parse_provenance(provenance)
    actual = fingerprint(path)
    problems = [f"missing field: {key}" for key in REQUIRED_FIELDS if key not in recorded]
    for key, value in actual.items():
        if key in recorded and recorded[key] != value:
            problems.append(f"{key}: recorded {recorded[key]}, actual {value}")
    return problems


def write_provenance(version: str) -> None:
    """Record the current fingerprint and the stated upstream version."""
    actual = fingerprint()
    fields = {
        "asset": ASSET.name,
        "sha256": actual["sha256"],
        "bytes": actual["bytes"],
        "lines": actual["lines"],
        "upstream-package": "frida-java-bridge",
        "upstream-version": version,
        "build-recipe": (
            "frida-compile index.js -o java-bridge-preamble.js "
            "(esbuild bundle; see the rebuild procedure below)"
        ),
        "rebuild-trigger": (
            "the first time this bundle needs an update: a frida-java-bridge "
            "security fix, or a break against a new Frida release"
        ),
        "pinned-by": "conductor/archive/reproducible_frida_bridge_bundle_20261016",
    }
    PROVENANCE.write_text(render(version=version, fields=fields), encoding="utf-8")
    print(f"pinned {ASSET.name} at {actual['sha256']} ({actual['bytes']} bytes)")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--check",
        action="store_true",
        help="verify the bundle against its pin (the default when no action is given)",
    )
    action.add_argument(
        "--write", action="store_true", help="record the bundle's current fingerprint"
    )
    parser.add_argument(
        "--version",
        default=None,
        help="upstream frida-java-bridge version the bundle was built from (required with --write)",
    )
    args = parser.parse_args(argv)

    if not ASSET.is_file():
        print(f"missing bundle: {ASSET}")
        return 1

    if args.write:
        if not args.version:
            print("--write needs --version: an unversioned pin is what let this drift")
            return 1
        write_provenance(args.version)
        return 0

    # Reaching here means --check was given, or no action at all: verification
    # is the default so a bare invocation cannot silently rewrite the pin.
    problems = mismatches(ASSET, PROVENANCE)
    if problems:
        print("Bundle and provenance disagree:")
        for problem in problems:
            print(f"  {problem}")
        return 1

    recorded = parse_provenance()
    print(
        f"{ASSET.name} matches its pin: {recorded['sha256'][:16]}... "
        f"({recorded['bytes']} bytes, {recorded['lines']} lines, "
        f"upstream {recorded.get('upstream-version', 'unknown')})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
