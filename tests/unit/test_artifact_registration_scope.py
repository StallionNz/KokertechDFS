"""An artifact is part of the case bundle or it is not an artifact (scan F-10).

Registration used to store a path outside the case root as an absolute path, so
the case verified only on the machine that wrote it, and a report output the
caller asked for elsewhere entered the manifest as if the bundle carried it.
"""

from __future__ import annotations

import pathlib

import pytest
from click.testing import CliRunner

from dfs.core.case import create_case_workspace, load_case_manifest, register_case_artifact
from dfs.core.exceptions import ArtifactOutsideCaseError
from dfs_headless_cli import report as report_cli
from dfs_headless_cli._tui_callback_helpers import _register_case_output


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-SCOPE", examiner="Examiner", title="Scope"
    )
    return case_dir


def test_registering_a_path_outside_the_case_raises_and_names_both_paths(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _case(tmp_path)
    outside = tmp_path / "export.csv"
    outside.write_text("a,b\n", encoding="utf-8")

    with pytest.raises(ArtifactOutsideCaseError) as excinfo:
        register_case_artifact(
            case_dir=case_dir, path=outside, category="derived", source_command="demo"
        )

    message = str(excinfo.value)
    assert str(outside.resolve()) in message
    assert str(case_dir.resolve()) in message
    # Refused by name, and no half-written record left behind.
    assert load_case_manifest(case_dir).artifacts == []


def test_a_refused_registration_never_hashes_the_outside_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dfs.core import _case_artifacts

    case_dir = _case(tmp_path)
    outside = tmp_path / "export.csv"
    outside.write_text("a,b\n", encoding="utf-8")
    hashed: list[pathlib.Path] = []

    def _record_hash(path: pathlib.Path) -> tuple[str, int]:
        hashed.append(pathlib.Path(path))
        raise AssertionError(f"hashing {path} before the path is accepted")

    monkeypatch.setattr(_case_artifacts, "sha256_file", _record_hash)

    with pytest.raises(ArtifactOutsideCaseError):
        register_case_artifact(
            case_dir=case_dir, path=outside, category="derived", source_command="demo"
        )

    assert hashed == []


def test_an_artifact_inside_the_case_still_registers(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    inside = case_dir / "evidence" / "capture.bin"
    inside.write_bytes(b"evidence")

    artifact = register_case_artifact(
        case_dir=case_dir, path=inside, category="forensics-dump", source_command="demo"
    )

    assert artifact.path == str(pathlib.Path("evidence") / "capture.bin")
    assert (case_dir / artifact.path).resolve() == inside.resolve()


def test_report_output_outside_the_case_is_written_but_not_registered(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _case(tmp_path)
    output = tmp_path / "r.html"

    result = CliRunner().invoke(
        report_cli.report,
        [
            "generate",
            "--template",
            "technical",
            "--format",
            "html",
            "--case-dir",
            str(case_dir),
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert output.exists()
    assert "not registered as an artifact" in result.output
    assert load_case_manifest(case_dir).artifacts == []


def test_report_output_inside_the_case_is_registered(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    output = case_dir / "reports" / "r.html"

    result = CliRunner().invoke(
        report_cli.report,
        [
            "generate",
            "--template",
            "technical",
            "--format",
            "html",
            "--case-dir",
            str(case_dir),
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "not registered" not in result.output
    assert [artifact.category for artifact in load_case_manifest(case_dir).artifacts] == [
        "report-html"
    ]


def test_the_tui_registration_helper_skips_an_outside_output(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    outside = tmp_path / "custody.html"
    outside.write_text("<h1>custody</h1>", encoding="utf-8")

    assert (
        _register_case_output(
            case_dir, path=outside, category="chain-of-custody", source_command="demo"
        )
        is None
    )
    assert load_case_manifest(case_dir).artifacts == []

    inside = case_dir / "reports" / "custody.html"
    inside.parent.mkdir(parents=True, exist_ok=True)
    inside.write_text("<h1>custody</h1>", encoding="utf-8")
    assert (
        _register_case_output(
            case_dir, path=inside, category="chain-of-custody", source_command="demo"
        )
        is not None
    )
    assert len(load_case_manifest(case_dir).artifacts) == 1
