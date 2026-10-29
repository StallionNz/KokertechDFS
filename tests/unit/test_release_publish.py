"""A tag must reach PyPI, and only the bytes the job already hashed.

`release` attached the wheel, the sdist, the bundle and `SHA256SUMS` to a GitHub
release, but nothing ever published a distribution: `pip install dfs` installed
nothing, and every claim about "the shipped package" rested on a wheel built by
hand on one workstation. This pins the publish job: the OIDC identity a PyPI
trusted publisher requires, a build-provenance attestation over the same files,
and the guarantee that what is uploaded is the artifact the release job hashed —
not a second build, and never the Windows bundle, which is not a distribution.

The workflow is read as text, like `test_bundle_version_gate.py` reads it: these
assertions are about the wiring a YAML parser would also see, and a step that
disappears must fail here rather than at 3 a.m. in a tag run.
"""

from __future__ import annotations

import pathlib
import re

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _workflow() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _job(workflow: str, name: str) -> str:
    """Return the YAML text of one top-level job, without the next one.

    Indentation is the only structure used: every job starts at two spaces under
    `jobs:`, and the file's comments are indented further, so a section ends at
    the next line that begins a sibling job.
    """
    start = workflow.index(f"\n  {name}:\n")
    section = workflow[start + 1 :]
    following = re.search(r"\n  [a-z][a-z0-9_-]*:\n", section[1:])
    return section if following is None else section[: following.start() + 1]


def test_publishing_runs_on_the_tag_after_the_release_job() -> None:
    publish = _job(_workflow(), "publish")

    assert "if: startsWith(github.ref, 'refs/tags/v')" in publish
    needs = re.search(r"needs: \[([^\]]*)\]", publish)
    assert needs is not None, "the publish job must declare what it waits for"
    assert "release" in [item.strip() for item in needs.group(1).split(",")]


def test_publishing_carries_the_identity_a_pypi_trusted_publisher_checks() -> None:
    """No password: the OIDC token *is* the identity, and the environment gates it."""
    publish = _job(_workflow(), "publish")

    assert "id-token: write" in publish
    assert "attestations: write" in publish
    assert re.search(r"environment:\s*\n\s*name:\s*pypi\b", publish) is not None
    assert "url: https://pypi.org/p/dfs" in publish


def test_only_the_distributions_that_were_hashed_are_uploaded() -> None:
    """The release job's wheel and sdist, copied by name — no rebuild, no bundle."""
    publish = _job(_workflow(), "publish")

    assert "pypa/gh-action-pypi-publish" in publish
    assert "packages-dir: dist/pypi/" in publish
    assert "dist/dfs-*.whl" in publish
    assert "dist/dfs-*.tar.gz" in publish
    # A second build would publish bytes no `SHA256SUMS` line describes.
    assert "uv build" not in publish
    # The Windows bundle is attached to the GitHub release, not to PyPI.
    assert "kokertechdfs-*.zip" not in publish


def test_the_wheel_and_sdist_carry_a_build_provenance_attestation() -> None:
    """`gh attestation verify` must be able to say which run and commit built it."""
    publish = _job(_workflow(), "publish")

    assert "actions/attest-build-provenance" in publish
    assert "subject-path:" in publish
    assert re.search(r"dist/dfs-\*\.whl", publish) is not None


def test_the_published_version_is_the_one_the_tag_names() -> None:
    """A `v1.4.0` tag over a 1.3.1 tree would upload dfs-1.3.1 under the wrong name."""
    workflow = _workflow()

    assert (
        re.search(r"check_bundle_version\.py[^\n]*--tag[^\n]*github\.ref_name", workflow)
        is not None
    )


def test_the_publish_job_reverifies_the_checksums_it_downloaded() -> None:
    """The sums travel with the files; re-check them here before they are public."""
    publish = _job(_workflow(), "publish")

    assert "sha256sum -c SHA256SUMS" in publish


def test_the_attestation_step_does_not_run_before_the_files_exist() -> None:
    """The attestation is over downloaded artifacts, so it follows the download."""
    publish = _job(_workflow(), "publish")

    # The `uses:` lines, not the first mention: the comments name the actions
    # too, and an ordering assertion over prose would pass for the wrong reason.
    download = publish.index("uses: actions/download-artifact")
    attest = publish.index("uses: actions/attest-build-provenance")
    upload = publish.index("uses: pypa/gh-action-pypi-publish")
    assert download < attest < upload
