"""A batch of registrations writes the case snapshot once, not once per file.

``extract all`` registers each output file in a loop, and every registration read
the whole manifest for its conflict check and rewrote ``case_manifest.json``:
200 outputs on a case that already held thousands of artifacts cost 200 full reads
and 200 whole-file writes. ``register_case_artifacts`` carries the manifest and
writes once — and writes nothing at all when the batch raises.
"""

from __future__ import annotations

import json
import pathlib
from collections.abc import Callable

import pytest

from dfs.core import _case_store
from dfs.core._case_artifacts import register_case_artifacts
from dfs.core.case import create_case_workspace, register_case_artifact
from dfs.core.exceptions import ArtifactOutsideCaseError


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-BATCH", examiner="Examiner", title="Batch"
    )
    return case_dir


def _evidence(case_dir: pathlib.Path, name: str) -> pathlib.Path:
    path = case_dir / "evidence" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(name.encode("utf-8"))
    return path


def _count_snapshot_writes(monkeypatch: pytest.MonkeyPatch) -> list[pathlib.Path]:
    """Record every ``case_manifest.json`` write the store performs."""
    writes: list[pathlib.Path] = []
    real_write_json: Callable[[pathlib.Path, object], object] = _case_store.write_json

    def counting_write_json(path: pathlib.Path, payload: object) -> object:
        writes.append(path)
        return real_write_json(path, payload)

    monkeypatch.setattr(_case_store, "write_json", counting_write_json)
    return writes


def _specs(paths: list[pathlib.Path]) -> list[dict[str, object]]:
    return [
        {
            "path": path,
            "category": "extract-all-output",
            "source_command": "extract all",
            "metadata": {"dataset": path.stem},
        }
        for path in paths
    ]


def test_a_batch_of_registrations_writes_the_manifest_once(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_dir = _case(tmp_path)
    register_case_artifact(
        case_dir=case_dir,
        path=_evidence(case_dir, "pre-existing.bin"),
        category="forensics-dump",
        source_command="demo",
    )
    batch = [_evidence(case_dir, f"output-{index}.json") for index in range(5)]
    writes = _count_snapshot_writes(monkeypatch)

    registrations = register_case_artifacts(case_dir=case_dir, specs=_specs(batch))

    assert len(registrations) == 5
    assert writes == [case_dir / "case_manifest.json"], (
        f"the batch wrote the snapshot {len(writes)} times, not once"
    )
    snapshot = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    # The single write is the complete result, not the first artifact of the batch.
    assert len(snapshot["artifacts"]) == 6
    # Paths are stored case-relative, so compare the names the batch registered.
    assert {pathlib.Path(item["path"]).name for item in snapshot["artifacts"]} >= {
        path.name for path in batch
    } | {"pre-existing.bin"}


def test_separate_registrations_still_write_once_each(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Batching is the batch entry point, not a change to every registration."""
    case_dir = _case(tmp_path)
    writes = _count_snapshot_writes(monkeypatch)

    for index in range(3):
        register_case_artifact(
            case_dir=case_dir,
            path=_evidence(case_dir, f"single-{index}.json"),
            category="extract-all-output",
            source_command="extract all",
        )

    assert len(writes) == 3


def test_a_failed_batch_leaves_the_snapshot_alone(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A half-registered batch must not publish a snapshot of a run that failed."""
    case_dir = _case(tmp_path)
    before = (case_dir / "case_manifest.json").read_text(encoding="utf-8")
    inside = _evidence(case_dir, "output-0.json")
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"not in the case")
    writes = _count_snapshot_writes(monkeypatch)

    with pytest.raises(ArtifactOutsideCaseError):
        register_case_artifacts(
            case_dir=case_dir,
            specs=_specs([inside]) + _specs([outside]),
        )

    assert writes == []
    assert (case_dir / "case_manifest.json").read_text(encoding="utf-8") == before
