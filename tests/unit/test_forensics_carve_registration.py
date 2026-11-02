"""A carved file is evidence, and the bundle must carry it beside its summary.

``dfs_headless_cli/forensics.py`` registered the ``carve_<name>.json`` summary and
stopped there, so the carved bytes themselves — the files an examiner would open —
were absent from ``case_manifest.json`` and therefore from every exported bundle.
"""

from __future__ import annotations

import pathlib

from click.testing import CliRunner

from dfs.core.case import create_case_workspace, load_case_manifest
from dfs_headless_cli.forensics import forensics

#: A JPEG as the carver sees it: header, payload, footer.
_JPEG = b"\x00" * 16 + b"\xff\xd8\xff" + b"carved evidence" + b"\xff\xd9" + b"\x00" * 16


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-CARVE", examiner="Tester", title="Carve")
    return case_dir


def test_each_carved_file_is_registered_beside_its_summary(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    image = tmp_path / "evidence.img"
    image.write_bytes(_JPEG)
    output_dir = case_dir / "derived"

    result = CliRunner().invoke(
        forensics,
        [
            "carve",
            str(image),
            "--output-dir",
            str(output_dir),
            "--case-dir",
            str(case_dir),
            "--max-matches",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    artifacts = load_case_manifest(case_dir).artifacts
    summary = [item for item in artifacts if item.category == "forensics-carve"]
    assert len(summary) == 1
    carved = [item for item in artifacts if item.category == "forensics-carve-output"]
    assert len(carved) == 1
    assert carved[0].path == str(pathlib.Path("derived") / "carved_000_jpg.jpg")
    assert (case_dir / carved[0].path).is_file()
    assert carved[0].parent_artifact_ids == [summary[0].artifact_id]
