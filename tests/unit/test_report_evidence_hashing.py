"""Generating a report must not read the whole evidence set twice.

`case_evidence_inventory` re-hashes every artifact. Report generation used to
build the inventory and then call the integrity report, which built another one,
so an N-artifact case cost 2N reads of the evidence.
"""

from __future__ import annotations

import pathlib

import pytest
from click.testing import CliRunner

import dfs.core._case_reporting as reporting
from dfs.core.case import create_case_workspace, register_case_artifact
from dfs.modules.reporting.context import build_report_context
from dfs_headless_cli.report import report as report_group


@pytest.fixture
def counted_hashes(monkeypatch: pytest.MonkeyPatch) -> list[pathlib.Path]:
    calls: list[pathlib.Path] = []
    original = reporting.sha256_file

    def counting(path: pathlib.Path) -> tuple[str, int]:
        calls.append(path)
        return original(path)

    monkeypatch.setattr(reporting, "sha256_file", counting)
    return calls


def _case_with_artifacts(tmp_path: pathlib.Path, count: int = 3) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-HASH", examiner="Examiner", title="Hash")
    for index in range(count):
        artifact = case_dir / "evidence" / f"file{index}.bin"
        artifact.write_bytes(b"evidence")
        register_case_artifact(
            case_dir=case_dir, path=artifact, category="forensics-dump", source_command="demo"
        )
    return case_dir


def test_one_report_hashes_each_artifact_once(
    tmp_path: pathlib.Path,
    counted_hashes: list[pathlib.Path],
) -> None:
    case_dir = _case_with_artifacts(tmp_path)

    build_report_context(case_id=None, artifacts=[], case_dir=case_dir)

    assert len(counted_hashes) == 3


def test_the_custody_command_hashes_each_artifact_once(
    tmp_path: pathlib.Path,
    counted_hashes: list[pathlib.Path],
) -> None:
    case_dir = _case_with_artifacts(tmp_path)

    result = CliRunner().invoke(report_group, ["chain-of-custody", "--case-dir", str(case_dir)])

    assert result.exit_code == 0, result.output
    assert len(counted_hashes) == 3


def test_the_counting_fixture_wraps_the_real_helper(
    counted_hashes: list[pathlib.Path],
) -> None:
    """Guard: the fixture records real hashes, not a stub."""
    digest, size = reporting.sha256_file(pathlib.Path(__file__))
    assert len(digest) == 64
    assert size > 0
    assert counted_hashes == [pathlib.Path(__file__)]
