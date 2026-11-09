"""Closing the manifest viewer must stop the hashing, not just the UI.

``stop()`` set a flag and joined for two seconds, but the worker had no
cancellation input and kept re-hashing every artifact of the case after the
dialog was gone. ``case_integrity_report`` now takes a cancellation event and
checks it between artifacts, so the work ends with the dialog.
"""

from __future__ import annotations

import pathlib
import threading

import pytest

import dfs.core._case_reporting as reporting
from dfs.core._case_artifacts import register_case_artifact
from dfs.core._case_common import create_case_workspace
from dfs.core._case_reporting import case_integrity_report
from dfs.core.exceptions import ExportCancelled


def _case_with_two_artifacts(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="C-1", examiner="ex", title="t")
    for name in ("a.bin", "b.bin"):
        artifact = case_dir / "evidence" / name
        artifact.write_bytes(b"evidence bytes")
        register_case_artifact(
            case_dir=case_dir,
            path=artifact,
            category="evidence",
            source_command="pull",
        )
    return case_dir


def test_a_cancelled_report_stops_before_hashing_the_next_artifact(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_dir = _case_with_two_artifacts(tmp_path)
    cancel = threading.Event()
    hashed: list[str] = []
    real_sha256_file = reporting.sha256_file

    def _cancel_after_first(path: pathlib.Path) -> tuple[str, int]:
        hashed.append(path.name)
        cancel.set()
        return real_sha256_file(path)

    monkeypatch.setattr(reporting, "sha256_file", _cancel_after_first)

    with pytest.raises(ExportCancelled, match="cancelled"):
        case_integrity_report(case_dir, cancel=cancel)

    assert hashed == ["a.bin"], "the artifact after the cancellation must not be read"


def test_an_uncancelled_report_still_returns_a_verdict(tmp_path: pathlib.Path) -> None:
    case_dir = _case_with_two_artifacts(tmp_path)

    report = case_integrity_report(case_dir, cancel=threading.Event())

    assert report["summary"]["verified_count"] == 2
