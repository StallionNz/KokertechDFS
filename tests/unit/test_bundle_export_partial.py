"""A cancelled bundle export must publish nothing, and report real progress.

``export_case_bundle`` wrote the ZIP straight to its final path, so a cancel
mid-export would have left a truncated archive where a bundle is expected — a
file whose name says "complete case" and whose contents stop at artifact three.
The wrapper now writes ``<output>.partial`` and renames it only after the engine
returns, so the published path only ever names a finished bundle.
"""

from __future__ import annotations

import pathlib

import pytest

from dfs.core.exceptions import ExportCancelled
from kokertechdfs.exports import export_case_bundle


def _case_with_artifacts(tmp_path: pathlib.Path, count: int = 3) -> pathlib.Path:
    from dfs.core.case import create_case_workspace, register_case_artifact

    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-PARTIAL",
        examiner="examiner@example.com",
        title="Partial",
    )
    for index in range(count):
        artifact = case_dir / "evidence" / f"capture-{index}.bin"
        artifact.write_bytes(b"evidence" * 8)
        register_case_artifact(
            case_dir=case_dir, path=artifact, category="forensics-dump", source_command="test"
        )
    return case_dir


def _published(case_dir: pathlib.Path) -> list[pathlib.Path]:
    return sorted(path for path in (case_dir / "exports").glob("*") if path.is_file())


def test_a_cancelled_export_publishes_nothing_and_leaves_no_partial(tmp_path: pathlib.Path):
    case_dir = _case_with_artifacts(tmp_path)
    seen: list[tuple[int, int]] = []

    def cancelled() -> bool:
        # Cancel after the first artifact has been written into the archive.
        return len(seen) >= 2

    with pytest.raises(ExportCancelled):
        export_case_bundle(
            case_dir,
            include_registered_artifacts=True,
            progress=lambda done, total: seen.append((done, total)),
            cancelled=cancelled,
        )

    assert seen[0] == (0, 3), f"progress did not start at zero of the real count: {seen}"
    assert _published(case_dir) == [], "a cancelled export published a file"


def test_a_finished_export_publishes_the_zip_and_counts_its_artifacts(tmp_path: pathlib.Path):
    case_dir = _case_with_artifacts(tmp_path)
    seen: list[tuple[int, int]] = []

    outcome = export_case_bundle(
        case_dir,
        include_registered_artifacts=True,
        progress=lambda done, total: seen.append((done, total)),
        cancelled=lambda: False,
    )

    assert seen[-1] == (3, 3), seen
    assert [done for done, _total in seen] == [0, 1, 2, 3], seen
    output = pathlib.Path(outcome["output"])
    assert output.is_file()
    assert output.parent == case_dir / "exports"
    assert [path.name for path in _published(case_dir)] == [output.name], (
        "the partial file outlived the export that published it"
    )
