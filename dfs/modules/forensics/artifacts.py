from __future__ import annotations

import dataclasses
import pathlib
from typing import Any

from dfs.modules.forensics._artifact_registry import (
    _APP_DATA_LIMIT,
    _FILE_SIZE_LIMIT,
    iter_registered_artifacts,
    parse_app_data_artifacts,
)
from dfs.modules.forensics.aleapp_compat import (
    import_aleapp_artifacts,
    looks_like_aleapp_output,
)


@dataclasses.dataclass(frozen=True)
class AleappArtifact:
    artifact_name: str
    artifact_family: str
    parser_id: str
    source_file: str
    records: list[dict[str, Any]]
    summary: dict[str, Any] = dataclasses.field(default_factory=dict)
    source_format: str | None = None


@dataclasses.dataclass(frozen=True)
class AppDataArtifact:
    source_file: str
    format: str
    key_count: int
    preview: list[dict[str, str]]
    root_tag: str | None = None


@dataclasses.dataclass(frozen=True)
class ProtobufArtifact:
    source_file: str
    format: str
    message_count: int
    field_count: int
    top_fields: list[dict[str, int]]
    messages: list[dict[str, Any]]
    wire_type_counts: dict[str, int] = dataclasses.field(default_factory=dict)
    nested_message_count: int = 0
    string_field_count: int = 0
    summary: dict[str, Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class ForensicsParseReport:
    input_dir: str
    artifacts: list[AleappArtifact]
    app_data: list[AppDataArtifact]
    protobuf_files: list[ProtobufArtifact]
    summary: dict[str, Any]
    aleapp_import: dict[str, Any] = dataclasses.field(default_factory=dict)


_ALEAPP_PARSER_PREFIX = "aleapp:"


def parse_directory_as_aleapp(
    input_dir: pathlib.Path, *, failed_files: list[dict[str, str]] | None = None
) -> list[AleappArtifact]:
    """Return the ALEAPP import's artifacts and the registered parsers' artifacts.

    The ALEAPP guess decides whether an export is imported. It does not decide
    whether the dump's own files are read: this used to return the first channel
    that produced a row (``imported.get("artifacts") or iter_registered_artifacts``),
    so one unrelated ``.tsv`` anywhere in a directory suppressed every registered
    parser in it — SMS and contacts left ``artifacts`` and ``failed_files``
    together. Both channels run now. The import comes first so a family both
    recognise keeps the export's records as the primary artifact.
    """
    imported = (
        import_aleapp_artifacts(input_dir)
        if looks_like_aleapp_output(input_dir)
        else {"artifacts": []}
    )
    rows = [
        *(imported.get("artifacts") or []),
        *iter_registered_artifacts(input_dir, failed_files=failed_files),
    ]
    return [
        AleappArtifact(
            artifact_name=item["artifact_name"],
            artifact_family=item["artifact_family"],
            parser_id=item["parser_id"],
            source_file=item["source_file"],
            records=item["records"],
            summary=item.get("summary") or {},
            source_format=(item.get("summary") or {}).get("source_format"),
        )
        for item in rows
    ]


def parse_forensics_directory(input_dir: pathlib.Path) -> ForensicsParseReport:
    aleapp_import = (
        import_aleapp_artifacts(input_dir) if looks_like_aleapp_output(input_dir) else {}
    )
    failed_files: list[dict[str, str]] = []
    artifacts = parse_directory_as_aleapp(input_dir, failed_files=failed_files)
    scan_info: dict[str, Any] = {
        "oversized_files": [],
        "app_data_truncated": False,
        "protobuf_truncated": False,
    }
    app_data_raw, protobuf_raw = parse_app_data_artifacts(input_dir, scan_info=scan_info)
    app_data = [AppDataArtifact(**item) for item in app_data_raw]
    protobuf_files = [ProtobufArtifact(**item) for item in protobuf_raw]
    family_counts: dict[str, int] = {}
    for artifact in artifacts:
        family_counts[artifact.artifact_family] = family_counts.get(artifact.artifact_family, 0) + 1
    summary = {
        "artifact_count": len(artifacts),
        "failed_files": failed_files,
        "truncated_scan": bool(
            scan_info["oversized_files"]
            or scan_info["app_data_truncated"]
            or scan_info["protobuf_truncated"]
        ),
        "scan_caps": {
            "app_data": _APP_DATA_LIMIT,
            "protobuf": _APP_DATA_LIMIT,
            "file_bytes": _FILE_SIZE_LIMIT,
        },
        **scan_info,
        "artifact_family_counts": family_counts,
        "app_data_count": len(app_data),
        "protobuf_count": len(protobuf_files),
        "input_dir": str(input_dir),
        "aleapp_compatible": bool(aleapp_import),
        "aleapp_imported_count": int(
            (aleapp_import.get("summary") or {}).get("artifact_count") or 0
        ),
        # artifact_count is the sum of the two channels; naming them keeps the
        # total from reading as one channel's findings (F-1 in
        # SCAN_REPORT_Dfs_20261105.md).
        "registry_artifact_count": sum(
            1 for artifact in artifacts if not artifact.parser_id.startswith(_ALEAPP_PARSER_PREFIX)
        ),
    }
    return ForensicsParseReport(
        input_dir=str(input_dir),
        artifacts=artifacts,
        app_data=app_data,
        protobuf_files=protobuf_files,
        summary=summary,
        aleapp_import=aleapp_import,
    )
