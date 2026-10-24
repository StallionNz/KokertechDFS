"""Tests for the reporting consolidation in export_case_bundle."""

from __future__ import annotations

import json
import pathlib
import zipfile
from typing import Any

from dfs.core._case_reporting import (
    case_integrity_report,
    case_lineage_graph,
    export_case_bundle,
    generate_case_chain_of_custody,
    summarize_case_manifest,
)
from dfs.core.case import create_case_workspace, load_case_manifest, register_case_artifact


def _create_case(case_dir: pathlib.Path, case_id: str = "TEST-001") -> None:
    """Create a proper case workspace using the production API."""
    create_case_workspace(case_dir=case_dir, case_id=case_id, examiner="Tester", title="Test Case")


def test_export_bundle_passes_manifest_to_report_functions(
    monkeypatch: Any, tmp_path: pathlib.Path
) -> None:
    """export_case_bundle should pass the loaded manifest to sub-functions
    rather than making them each load it independently."""
    from dfs.core import _case_reporting as reporting_mod

    case_dir = tmp_path / "case"
    _create_case(case_dir)
    output_path = tmp_path / "export.zip"

    # Track whether _manifest is passed to summarize_case_manifest.
    manifest_passed = []
    original_summarize = reporting_mod.summarize_case_manifest

    def tracking_summarize(*args: Any, **kwargs: Any) -> Any:
        manifest_passed.append(kwargs.get("_manifest") is not None)
        return original_summarize(*args, **kwargs)

    monkeypatch.setattr(reporting_mod, "summarize_case_manifest", tracking_summarize)

    export_case_bundle(
        case_dir=case_dir,
        output_path=output_path,
    )

    # The _manifest kwarg should have been passed (not None).
    assert manifest_passed == [True], f"Expected _manifest to be passed, got {manifest_passed}"


def test_export_bundle_matches_independent_calls(tmp_path: pathlib.Path) -> None:
    """The optimized bundle export should produce the same reporting payloads
    as calling each reporting function independently."""
    case_dir = tmp_path / "case"
    _create_case(case_dir)

    # Call each function independently.
    summary_indep = summarize_case_manifest(case_dir)
    graph_indep = case_lineage_graph(case_dir)
    integrity_indep = case_integrity_report(case_dir)

    # Now run the bundle export.
    output_path = tmp_path / "export.zip"
    payload = export_case_bundle(
        case_dir=case_dir,
        output_path=output_path,
    )

    # The bundle payload should contain the same reporting data.
    assert payload["summary"] == summary_indep
    assert payload["graph"] == graph_indep
    assert payload["integrity_summary"] == integrity_indep["summary"]

    # The ZIP should contain the same JSON blobs.
    with zipfile.ZipFile(output_path, "r") as zf:
        summary_zip = json.loads(zf.read(f"{payload['case_id']}/bundle/case_summary.json"))
        graph_zip = json.loads(zf.read(f"{payload['case_id']}/bundle/case_graph.json"))
        integrity_zip = json.loads(zf.read(f"{payload['case_id']}/bundle/integrity_report.json"))

    assert summary_zip == summary_indep
    assert graph_zip == graph_indep
    # Integrity report contains a timestamp that differs between calls;
    # compare everything except the timestamp.
    assert {k: v for k, v in integrity_zip.items() if k != "verified_at_utc"} == {
        k: v for k, v in integrity_indep.items() if k != "verified_at_utc"
    }


def test_report_functions_standalone_without_manifest_kwarg(
    tmp_path: pathlib.Path,
) -> None:
    """Reporting functions should still work when called without the _manifest kwarg."""
    case_dir = tmp_path / "case"
    _create_case(case_dir)

    summary = summarize_case_manifest(case_dir)
    assert summary["case_id"] == "TEST-001"

    graph = case_lineage_graph(case_dir)
    assert graph["case_id"] == "TEST-001"

    integrity = case_integrity_report(case_dir)
    assert integrity["case_id"] == "TEST-001"

    custody = generate_case_chain_of_custody(case_dir)
    assert isinstance(custody, str)


def test_build_report_context_loads_the_manifest_once(
    monkeypatch: Any, tmp_path: pathlib.Path
) -> None:
    """PERF-2: one store read serves the summary, the inventory and the verdict."""
    from dfs.core import _case_reporting as reporting_mod
    from dfs.modules.reporting import context as context_mod

    case_dir = tmp_path / "case"
    _create_case(case_dir)
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="demo"
    )

    loads: list[str] = []
    real_context_load = context_mod.load_case_manifest
    real_reporting_load = reporting_mod.load_case_manifest

    def counting_context_load(path: pathlib.Path) -> Any:
        loads.append(f"context:{path}")
        return real_context_load(path)

    def counting_reporting_load(path: pathlib.Path) -> Any:
        loads.append(f"reporting:{path}")
        return real_reporting_load(path)

    monkeypatch.setattr(context_mod, "load_case_manifest", counting_context_load)
    monkeypatch.setattr(reporting_mod, "load_case_manifest", counting_reporting_load)

    context_mod.build_report_context(case_id=None, artifacts=[], case_dir=case_dir)

    assert len(loads) == 1, f"expected one manifest load, saw {loads}"


def test_bundle_export_hashes_each_artifact_once(monkeypatch: Any, tmp_path: pathlib.Path) -> None:
    """PERF-3: the export reads each artifact's bytes once, not twice."""
    from dfs.core import _case_reporting as reporting_mod

    case_dir = tmp_path / "case"
    _create_case(case_dir)
    for index in range(3):
        artifact = case_dir / "evidence" / f"capture-{index}.bin"
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_bytes(b"evidence")
        register_case_artifact(
            case_dir=case_dir,
            path=artifact,
            category="forensics-dump",
            source_command="demo",
        )

    hashed: list[str] = []
    real_hash = reporting_mod.sha256_file

    def counting_hash(path: pathlib.Path) -> Any:
        hashed.append(str(path))
        return real_hash(path)

    monkeypatch.setattr(reporting_mod, "sha256_file", counting_hash)

    export_case_bundle(case_dir=case_dir, output_path=tmp_path / "bundle.zip")

    assert len(hashed) == 3, f"each artifact must be hashed once, saw {hashed}"
