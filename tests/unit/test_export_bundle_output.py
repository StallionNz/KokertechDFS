"""The GUI bundle wrapper must name the file it wrote.

``kokertechdfs.exports.export_case_bundle`` documents that it returns "the
engine's outcome dict with an additional ``output`` key for the GUI" and then
returned the engine dict untouched. The engine names the file ``bundle_path``,
so every ``outcome.get("output", "")`` in the GUI read an empty string: the
bundle-export banner said ``Bundle exported: `` with no path, ``set_last_export``
cleared the path instead of remembering it, and Open Report stayed disabled over
a zip that was sitting in ``<case>/exports``.
"""

from __future__ import annotations

import pathlib

from dfs.core.case import create_case_workspace, register_case_artifact
from kokertechdfs.exports import export_case_bundle


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-BUNDLE",
        examiner="examiner@example.com",
        title="Bundle",
    )
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="unit"
    )
    return case_dir


def test_the_wrapper_names_the_file_it_wrote(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    payload = export_case_bundle(case_dir)

    assert "output" in payload, sorted(payload)
    assert payload["output"] == payload["bundle_path"]
    assert pathlib.Path(payload["output"]).is_file()
