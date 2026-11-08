import dataclasses
import json
import pathlib
from types import SimpleNamespace

from click.testing import CliRunner

from tests.fixtures import sqlite_wal as wal_fixture


def _console() -> SimpleNamespace:
    return SimpleNamespace(print_json=lambda *_a, **_k: None, print=lambda *_a, **_k: None)


def _capturing_console(printed: list[str]) -> SimpleNamespace:
    return SimpleNamespace(
        print_json=lambda *_a, **_k: None,
        print=lambda message="", *_a, **_k: printed.append(str(message)),
    )


def _sms_messages(tmp_path: pathlib.Path, count: int = 6) -> pathlib.Path:
    """Messages one minute apart starting at 1_700_000_000_000 (22:13:20 UTC)."""
    path = tmp_path / "sms.json"
    path.write_text(
        json.dumps(
            [
                {
                    "address": "+1",
                    "body": f"m{index}",
                    "date_ms": 1_700_000_000_000 + index * 60_000,
                }
                for index in range(count)
            ]
        ),
        encoding="utf-8",
    )
    return path


def _invoke(cmd, args, obj=None):
    runner = CliRunner()
    result = runner.invoke(cmd, args, obj=obj)
    assert result.exit_code == 0, result.output
    return result


@dataclasses.dataclass
class _Row:
    name: str


@dataclasses.dataclass
class _Analysis:
    path: str
    tables: list[_Row]
    objects: list[dict[str, object]] = dataclasses.field(default_factory=list)
    #: Mirrors ``SqliteAnalysis.summary``; the CLI reads the truncation marker
    #: from it, so a double without it is not the production shape.
    summary: dict[str, object] = dataclasses.field(default_factory=dict)
    #: Mirrors ``SqliteAnalysis.pragma``, which the CLI reads for the header's
    #: journal version.
    pragma: dict[str, object] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class _ParsedReport:
    input_dir: str
    artifacts: list[dict[str, object]]
    app_data: list[dict[str, object]]
    protobuf_files: list[dict[str, object]]
    summary: dict[str, int]


def test_parse_surfaces_report_failed_files_and_caps(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import forensics as forensics_cli
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    (tmp_path / "sms.json").write_text('[{"body":', encoding="utf-8")
    (tmp_path / "contacts.json").write_text('[{"name":"Alice"}]', encoding="utf-8")
    (tmp_path / "large.pb").write_bytes(b"x" * 1_000_001)
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    result = CliRunner().invoke(forensics_cli.forensics, ["parse", "--input-dir", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert any("1 artifact" in line and "1 failed" in line and "capped" in line for line in printed)

    callback_result = build_tui_callback(DummyApp())("forensics.parse", {"path": str(tmp_path)})
    assert callback_result is not None and callback_result["ok"] is True
    assert "1 failed" in callback_result["message"]
    assert "capped" in callback_result["message"]


def test_timeline_surfaces_report_unreadable_sources(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import forensics as forensics_cli
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    sms = tmp_path / "sms.json"
    sms.write_text('[{"body":', encoding="utf-8")
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    result = CliRunner().invoke(forensics_cli.forensics, ["timeline", "--sms", str(sms)])
    assert result.exit_code == 0, result.output
    assert any("1 failed source" in line for line in printed)
    callback_result = build_tui_callback(DummyApp())("forensics.timeline", {"sms": str(sms)})
    assert callback_result is not None and callback_result["ok"] is True
    assert "1 failed source" in callback_result["message"]


def test_timeline_names_an_inferred_timestamp(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A media time parsed from a file name is an inference, and both surfaces say so."""
    from dfs_headless_cli import forensics as forensics_cli
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    media = tmp_path / "media.json"
    media.write_text(
        json.dumps([{"path": "/sdcard/DCIM/IMG_20240203_040506.jpg"}]), encoding="utf-8"
    )
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(forensics_cli.forensics, ["timeline", "--media", str(media)])

    assert result.exit_code == 0, result.output
    assert any("inferred" in line for line in printed)
    callback_result = build_tui_callback(DummyApp())("forensics.timeline", {"media": str(media)})
    assert callback_result is not None and callback_result["ok"] is True
    assert "inferred" in callback_result["message"]


def test_timeline_surfaces_an_incomplete_parse_report(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A report that names failed inputs must not print as a clean timeline."""
    from dfs_headless_cli import forensics as forensics_cli

    parsed = tmp_path / "parsed_artifacts.json"
    parsed.write_text(
        json.dumps(
            {
                "artifacts": [],
                "summary": {
                    "artifact_count": 0,
                    "failed_files": [
                        {"path": "sms.json", "parser_id": "android-sms", "error": "E: x"}
                    ],
                    "truncated_scan": False,
                },
            }
        ),
        encoding="utf-8",
    )
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(
        forensics_cli.forensics, ["timeline", "--parsed-artifacts", str(parsed)]
    )

    assert result.exit_code == 0, result.output
    assert any("1 failed source" in line for line in printed)


def test_recover_reports_a_truncated_scan_instead_of_refusing(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """``--max-bytes`` is how much to scan; the payload must carry that it was cut."""
    from dfs.modules.forensics import recovery as recovery_mod
    from dfs_headless_cli import forensics as forensics_cli

    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = (4096).to_bytes(2, "big")
    big = tmp_path / "big.db"
    big.write_bytes(bytes(header) + b"\x00" * 4_000)
    monkeypatch.setattr(
        forensics_cli, "recover_deleted_records", recovery_mod.recover_deleted_records
    )
    monkeypatch.setattr(forensics_cli, "console", _console())
    output = tmp_path / "recovered.json"

    _invoke(
        forensics_cli.recover_cmd,
        [str(big), "--max-bytes", "2048", "--output", str(output)],
    )

    summary = json.loads(output.read_text(encoding="utf-8"))["summary"]
    assert summary["truncated"] is True
    assert summary["scanned_bytes"] == 2048
    assert summary["budget_bytes"] == 2048


def _wal_frames(frames: list[tuple[int, int]], page_size: int = 4096) -> bytes:
    """A real WAL whose frames are ``(page_number, db_pages_after_commit)``.

    Delegates to ``tests.fixtures.sqlite_wal`` so the fixture carries the magic,
    version, page size, salts and checksums a WAL written by SQLite carries — a
    32-byte zero prefix is not a WAL and a reader that accepts one accepts any
    file named ``-wal``.
    """
    return wal_fixture.build(frames, page_size=page_size)


def test_recover_reports_the_wal_transaction_sequence(monkeypatch, tmp_path: pathlib.Path) -> None:
    """CFTT SFT-08 asks for the sequence of transactions; the console says it."""
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "wal.db", 2)
    wal = tmp_path / "wal.db-wal"
    wal.write_bytes(_wal_frames([(1, 0), (2, 2), (1, 0), (3, 3), (1, 0)]))
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(forensics_cli.forensics, ["recover", str(db)])

    assert result.exit_code == 0, result.output
    line = next(line for line in printed if line.startswith("WAL:"))
    assert "WAL: 3 transactions" in line
    assert "2 committed" in line
    assert "frames 0-1" in line
    assert "frames 2-3" in line
    assert "frame 4 never committed" in line


def test_recover_says_nothing_about_a_wal_that_is_not_there(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "nowal.db", 2)
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(forensics_cli.forensics, ["recover", str(db)])

    assert result.exit_code == 0, result.output
    assert not [line for line in printed if line.startswith("WAL:")]


def test_recover_passes_the_budget_and_fragment_cap_through(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """Both limits reach the engine; the fragment cap was unreachable before."""
    from dfs_headless_cli import forensics as forensics_cli

    seen: dict[str, object] = {}

    def fake(path, **kwargs):
        seen.update(kwargs)
        return {"fragments": [], "summary": {}}

    monkeypatch.setattr(forensics_cli, "recover_deleted_records", fake)
    monkeypatch.setattr(forensics_cli, "console", _console())
    db = tmp_path / "x.db"
    db.write_bytes(b"db")

    _invoke(
        forensics_cli.recover_cmd,
        [str(db), "--max-fragments", "12", "--max-bytes", "4096"],
    )

    assert seen == {"max_fragments": 12, "max_bytes": 4096}


def _database_with_url_pages(path: pathlib.Path, count: int) -> pathlib.Path:
    """One URL per page, so the fragment count is exactly *count*."""
    page_size = 4096
    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = page_size.to_bytes(2, "big")
    pages = [bytes(header) + b"\x00" * (page_size - len(header))]
    for index in range(count):
        page = bytearray(page_size)
        url = f"https://example.com/{index:03d}".encode()
        page[300 : 300 + len(url)] = url
        pages.append(bytes(page))
    path.write_bytes(b"".join(pages))
    return path


def test_recover_names_the_fragment_cap_when_it_binds(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A capped run must not read as a census — on the console or in the case.

    `--max-fragments` stopped the scan and only `truncated` (the byte budget) was
    reported, so the count printed was indistinguishable from a full recovery.
    """
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "many.db", 12)
    printed: list[str] = []
    registered: list[dict[str, object]] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    monkeypatch.setattr(
        forensics_cli,
        "case_output_path",
        lambda case_dir, area, filename: case_dir / area / filename,
    )
    monkeypatch.setattr(
        forensics_cli, "register_case_artifact", lambda **kwargs: registered.append(kwargs)
    )
    monkeypatch.setattr(forensics_cli, "find_case_artifact", lambda *_a, **_k: None)
    case_dir = tmp_path / "case"
    (case_dir / "derived").mkdir(parents=True)

    result = CliRunner().invoke(
        forensics_cli.forensics,
        ["recover", str(db), "--max-fragments", "5", "--case-dir", str(case_dir)],
    )

    assert result.exit_code == 0, result.output
    cap_line = next(line for line in printed if line.startswith("Fragment cap:"))
    assert "--max-fragments 5" in cap_line
    assert "sample" in cap_line
    metadata = registered[0]["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["max_fragments"] == 5
    assert metadata["fragment_cap_reached"] is True


def test_recover_says_nothing_about_a_cap_that_did_not_bind(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "few.db", 3)
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(
        forensics_cli.forensics, ["recover", str(db), "--max-fragments", "50"]
    )

    assert result.exit_code == 0, result.output
    assert not [line for line in printed if line.startswith("Fragment cap:")]


def test_the_tui_says_a_recovery_was_capped(tmp_path: pathlib.Path) -> None:
    """The panel's one-line answer is a count; a capped count must say so."""
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    db = _database_with_url_pages(tmp_path / "tui-many.db", 600)
    callback = build_tui_callback(DummyApp())

    result = callback("forensics.recover", {"path": str(db)})

    assert result is not None
    assert result["ok"] is True, result
    assert "500-fragment cap" in result["message"], result["message"]
    assert "sample" in result["message"]


def test_carve_passes_the_ceiling_through(monkeypatch, tmp_path: pathlib.Path) -> None:
    """The raw-image ceiling is settable from the command that reads the image."""
    from dfs_headless_cli import forensics as forensics_cli

    seen: dict[str, object] = {}

    def fake(input_path, output_dir, **kwargs):
        seen.update(kwargs)
        return {"carved_count": 0, "input": str(input_path), "output_dir": str(output_dir)}

    monkeypatch.setattr(forensics_cli, "carve_deleted_files", fake)
    monkeypatch.setattr(forensics_cli, "console", _console())
    image = tmp_path / "image.bin"
    image.write_bytes(b"img")

    _invoke(
        forensics_cli.carve_cmd,
        [str(image), "--output-dir", str(tmp_path / "carved"), "--max-bytes", "4096"],
    )

    assert seen["max_bytes"] == 4096


def test_timeline_reports_a_capped_event_list(monkeypatch, tmp_path: pathlib.Path) -> None:
    """``--max-events`` accepts a cap and the omission reaches the operator."""
    from dfs_headless_cli import forensics as forensics_cli

    sms = tmp_path / "sms.json"
    sms.write_text(
        json.dumps(
            [
                {"address": "+1", "body": f"m{index}", "date_ms": 1_700_000_000_000 + index}
                for index in range(4)
            ]
        ),
        encoding="utf-8",
    )
    output = tmp_path / "timeline.json"
    monkeypatch.setattr(forensics_cli, "console", _console())

    result = CliRunner().invoke(
        forensics_cli.timeline_cmd,
        ["--sms", str(sms), "--max-events", "2", "--output", str(output)],
    )

    assert result.exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["event_count"] == 2
    assert payload["truncated"] is True
    assert payload["hidden_count"] == 2
    assert [event["summary"] for event in payload["events"]] == ["m2", "m3"]


def test_timeline_accepts_an_iso_window_and_names_the_instants(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """A window is how a long timeline is paged; the operator sees the instants used."""
    from dfs_headless_cli import forensics as forensics_cli

    sms = _sms_messages(tmp_path)
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    output = tmp_path / "timeline.json"

    result = CliRunner().invoke(
        forensics_cli.timeline_cmd,
        [
            "--sms",
            str(sms),
            "--since",
            "2023-11-14T22:14:20Z",
            "--until",
            "2023-11-14T22:16:20+00:00",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert [event["summary"] for event in payload["events"]] == ["m1", "m2", "m3"]
    assert payload["since_ms"] == 1_700_000_060_000
    assert payload["until_ms"] == 1_700_000_180_000
    assert payload["out_of_window_count"] == 3
    window_line = next(line for line in printed if line.startswith("Timeline window:"))
    assert "2023-11-14 22:14:20 UTC" in window_line
    assert "2023-11-14 22:16:20 UTC" in window_line
    assert "3 of 6 events fall outside it" in window_line


def test_timeline_accepts_epoch_milliseconds_and_an_open_window(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """Epoch milliseconds need no timezone guess, and one bound is a valid window."""
    from dfs_headless_cli import forensics as forensics_cli

    sms = _sms_messages(tmp_path)
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    output = tmp_path / "timeline.json"

    result = CliRunner().invoke(
        forensics_cli.timeline_cmd,
        ["--sms", str(sms), "--since", "1700000180000", "--output", str(output)],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert [event["summary"] for event in payload["events"]] == ["m3", "m4", "m5"]
    assert payload["until_ms"] is None
    assert payload["out_of_window_count"] == 3
    window_line = next(line for line in printed if line.startswith("Timeline window:"))
    assert "2023-11-14 22:16:20 UTC onward" in window_line


def test_timeline_refuses_a_window_that_ends_before_it_starts(tmp_path: pathlib.Path) -> None:
    """An inverted window would write an empty report that looks like no activity."""
    from dfs_headless_cli import forensics as forensics_cli

    output = tmp_path / "timeline.json"

    result = CliRunner().invoke(
        forensics_cli.timeline_cmd,
        [
            "--sms",
            str(_sms_messages(tmp_path)),
            "--since",
            "1700000180000",
            "--until",
            "1700000060000",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 2
    assert "--since" in result.output
    assert "--until" in result.output
    assert not output.exists()


def test_timeline_refuses_an_unparseable_bound(tmp_path: pathlib.Path) -> None:
    """A typo in a bound must not silently become an unbounded timeline."""
    from dfs_headless_cli import forensics as forensics_cli

    result = CliRunner().invoke(
        forensics_cli.timeline_cmd,
        ["--sms", str(_sms_messages(tmp_path)), "--since", "last tuesday"],
    )

    assert result.exit_code == 2
    assert "--since" in result.output


def test_timeline_reports_a_sampled_undated_list(monkeypatch, tmp_path: pathlib.Path) -> None:
    """The undated list is capped; the console line has to say it is a sample."""
    from dfs_headless_cli import forensics as forensics_cli

    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))
    monkeypatch.setattr(
        forensics_cli,
        "build_timeline_report",
        lambda **_kwargs: {
            "event_count": 0,
            "total_event_count": 0,
            "hidden_count": 0,
            "truncated": False,
            "max_events": 5000,
            "since_ms": None,
            "until_ms": None,
            "out_of_window_count": 0,
            "undated_item_count": 60,
            "undated_truncated": True,
            "undated_hidden_count": 20,
            "undated_max_items": 40,
            "undated_items": [{}] * 40,
            "sources": [],
            "summary": {},
            "events": [],
        },
    )

    _invoke(forensics_cli.timeline_cmd, [])

    assert "Undated items truncated: showing 40 of 60 items (20 omitted)" in printed, printed


def test_carve_reports_a_short_carve_and_writes_nothing(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """The operator gets the sentence, not a directory holding a truncated artifact."""
    from dfs.modules.forensics import carving as carving_mod
    from dfs_headless_cli import forensics as forensics_cli

    payload = bytearray(4 * 1024 * 1024)
    payload[0:3] = b"\xff\xd8\xff"
    payload[3 * 1024 * 1024 : 3 * 1024 * 1024 + 2] = b"\xff\xd9"
    image = tmp_path / "image.bin"
    image.write_bytes(bytes(payload))
    block = 256 * 1024
    monkeypatch.setattr(carving_mod, "COPY_CHUNK_BYTES", block)
    original = carving_mod._InputReader.read_at

    def read_at(self, offset, length):
        if length == block and offset > 0:
            return b""
        return original(self, offset, length)

    monkeypatch.setattr(carving_mod._InputReader, "read_at", read_at)
    monkeypatch.setattr(forensics_cli, "carve_deleted_files", carving_mod.carve_deleted_files)
    monkeypatch.setattr(forensics_cli, "console", _console())
    output_dir = tmp_path / "carved"

    result = CliRunner().invoke(
        forensics_cli.carve_cmd, [str(image), "--output-dir", str(output_dir)]
    )

    assert result.exit_code == 1
    # Rich wraps the sentence, so the parts are asserted separately.
    assert "carved_000_jpg.jpg" in result.output
    assert "3145730" in result.output, "the reason must reach the operator"
    assert "262144" in result.output
    assert list(output_dir.iterdir()) == [], "nothing is published from a failed carve"


def test_forensics_helper_functions(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    captured: list[dict[str, object]] = []
    monkeypatch.setattr(
        forensics_cli,
        "case_output_path",
        lambda case_dir, area, filename: case_dir / area / filename,
    )
    monkeypatch.setattr(
        forensics_cli, "register_case_artifact", lambda **kwargs: captured.append(kwargs)
    )

    explicit, derived = forensics_cli._resolve_forensics_output(
        tmp_path / "x.json", None, area="derived", filename="a.json"
    )
    assert explicit == tmp_path / "x.json"
    assert derived is False

    none_path, none_derived = forensics_cli._resolve_forensics_output(
        None, None, area="derived", filename="a.json"
    )
    assert none_path is None
    assert none_derived is False

    case_dir = tmp_path / "case"
    case_dir.mkdir()
    derived_path, derived = forensics_cli._resolve_forensics_output(
        None, case_dir, area="derived", filename="a.json"
    )
    assert derived is True
    assert derived_path == case_dir / "derived" / "a.json"

    forensics_cli._register_forensics_output(
        case_dir=None, output=tmp_path / "skip.json", category="c", source_command="cmd"
    )
    assert captured == []

    forensics_cli._register_forensics_output(
        case_dir=case_dir,
        output=tmp_path / "artifact.json",
        category="intel",
        source_command="cmd",
        input_paths=["a"],
        metadata={"ok": True},
    )
    assert captured[0]["category"] == "intel"

    monkeypatch.setattr(
        forensics_cli,
        "find_case_artifact",
        lambda _case_dir, path: (
            SimpleNamespace(artifact_id=f"artifact:{path.name}")
            if path.name != "missing.json"
            else None
        ),
    )
    parent_ids = forensics_cli._parent_artifact_ids(
        case_dir,
        [str(tmp_path / "a.json"), str(tmp_path / "a.json"), str(tmp_path / "missing.json")],
    )
    assert parent_ids == ["artifact:a.json"]


def test_forensics_cli_output_branches(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    monkeypatch.setattr(forensics_cli, "console", _console())
    monkeypatch.setattr(
        forensics_cli,
        "case_output_path",
        lambda case_dir, area, filename: case_dir / area / filename,
    )
    monkeypatch.setattr(forensics_cli, "register_case_artifact", lambda **_kwargs: None)
    monkeypatch.setattr(
        forensics_cli,
        "find_case_artifact",
        lambda *_a, **_k: SimpleNamespace(artifact_id="parent-1"),
    )

    def _snapshot(_devices, _serial, output_path, paths, full, encrypt, progress_callback):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("snapshot", encoding="utf-8")
        output_path.with_suffix(output_path.suffix + ".meta.json").write_text(
            "{}", encoding="utf-8"
        )
        output_path.with_suffix(output_path.suffix + ".key").write_text("key", encoding="utf-8")
        progress_callback({"message": "Done"})
        return output_path

    monkeypatch.setattr(forensics_cli, "create_snapshot", _snapshot)
    monkeypatch.setattr(
        forensics_cli,
        "analyze_sqlite",
        lambda path: _Analysis(path=str(path), tables=[_Row("t1")], objects=[{"kind": "index"}]),
    )
    monkeypatch.setattr(
        forensics_cli,
        "build_timeline_report",
        lambda **_k: {
            "event_count": 2,
            "sources": [{"path": str(tmp_path / "src.json")}],
            "events": [{"ts_ms": 1}],
        },
    )
    monkeypatch.setattr(
        forensics_cli,
        "parse_forensics_directory",
        lambda source_dir: _ParsedReport(
            input_dir=str(source_dir),
            artifacts=[{"source_file": str(source_dir / "a.bin")}],
            app_data=[],
            protobuf_files=[],
            summary={"artifact_count": 1, "protobuf_count": 0, "aleapp_imported_count": 1},
        ),
    )
    monkeypatch.setattr(forensics_cli, "looks_like_aleapp_output", lambda *_a, **_k: True)
    monkeypatch.setattr(
        forensics_cli,
        "decode_protobuf_file",
        lambda path: {
            "message_count": 1,
            "field_count": 2,
            "nested_message_count": 0,
            "path": str(path),
        },
    )
    monkeypatch.setattr(
        forensics_cli, "correlate_artifacts_json_blobs", lambda blobs: {"input_count": len(blobs)}
    )
    monkeypatch.setattr(
        forensics_cli,
        "recover_deleted_records",
        lambda _path, **_k: {
            "fragments": [{"text": "x"}],
            "summary": {"high_confidence_count": 1},
        },
    )
    monkeypatch.setattr(
        forensics_cli,
        "carve_deleted_files",
        lambda input_path, output_dir, **_k: {
            "carved_count": 1,
            "input": str(input_path),
            "output_dir": str(output_dir),
        },
    )

    app = SimpleNamespace(devices=SimpleNamespace())
    case_dir = tmp_path / "case"
    case_dir.mkdir()
    sample_dir = tmp_path / "forensics"
    sample_dir.mkdir()
    sqlite_path = tmp_path / "sample.sqlite"
    sqlite_path.write_text("db", encoding="utf-8")
    proto_path = tmp_path / "msg.bin"
    proto_path.write_bytes(b"abc")
    json_path = tmp_path / "data.json"
    json_path.write_text(json.dumps([{"a": 1}]), encoding="utf-8")
    out_dir = tmp_path / "carved"

    _invoke(
        forensics_cli.forensics,
        [
            "snapshot",
            "-s",
            "S",
            "--full",
            "--encrypt",
            "--path",
            "/sdcard/demo",
            "--case-dir",
            str(case_dir),
        ],
        obj=app,
    )
    _invoke(forensics_cli.forensics, ["sqlite", str(sqlite_path), "--case-dir", str(case_dir)])
    _invoke(
        forensics_cli.forensics,
        [
            "timeline",
            "--sms",
            str(json_path),
            "--browser",
            str(json_path),
            "--case-dir",
            str(case_dir),
        ],
    )
    _invoke(
        forensics_cli.forensics,
        ["parse", "--input-dir", str(sample_dir), "--case-dir", str(case_dir)],
    )
    _invoke(
        forensics_cli.forensics, ["import-aleapp", str(sample_dir), "--case-dir", str(case_dir)]
    )
    _invoke(
        forensics_cli.forensics, ["decode-protobuf", str(proto_path), "--case-dir", str(case_dir)]
    )
    _invoke(
        forensics_cli.forensics,
        [
            "correlate",
            "--input",
            str(json_path),
            "--input",
            str(json_path),
            "--case-dir",
            str(case_dir),
        ],
    )
    _invoke(forensics_cli.forensics, ["recover", str(sqlite_path), "--case-dir", str(case_dir)])
    _invoke(
        forensics_cli.forensics,
        [
            "carve",
            str(sqlite_path),
            "--output-dir",
            str(out_dir),
            "--source",
            "sqlite",
            "--max-matches",
            "3",
            "--case-dir",
            str(case_dir),
        ],
    )

    assert (case_dir / "evidence" / "snapshot_S.tar").exists()
    assert json.loads((case_dir / "derived" / "sqlite_sample.json").read_text(encoding="utf-8"))[
        "path"
    ].endswith("sample.sqlite")
    assert (
        json.loads((case_dir / "derived" / "timeline.json").read_text(encoding="utf-8"))[
            "event_count"
        ]
        == 2
    )
    assert (
        json.loads((case_dir / "derived" / "parsed_artifacts.json").read_text(encoding="utf-8"))[
            "summary"
        ]["artifact_count"]
        == 1
    )
    assert (
        json.loads((out_dir / "carve_sample.json").read_text(encoding="utf-8"))["carved_count"] == 1
    )


def test_forensics_cli_error_branches(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    monkeypatch.setattr(forensics_cli, "console", _console())
    monkeypatch.setattr(forensics_cli, "looks_like_aleapp_output", lambda *_a, **_k: False)
    monkeypatch.setattr(forensics_cli, "decode_protobuf_file", lambda *_a, **_k: None)
    runner = CliRunner()

    sample_dir = tmp_path / "forensics"
    sample_dir.mkdir()
    proto_path = tmp_path / "msg.bin"
    proto_path.write_bytes(b"abc")

    snapshot = runner.invoke(forensics_cli.forensics, ["snapshot", "-s", "S"])
    assert snapshot.exit_code != 0
    assert "either --output or --case-dir is required" in snapshot.output.lower()

    parse = runner.invoke(forensics_cli.forensics, ["parse"])
    assert parse.exit_code != 0
    assert "either --aleapp or --input-dir is required" in parse.output.lower()

    aleapp = runner.invoke(forensics_cli.forensics, ["import-aleapp", str(sample_dir)])
    assert aleapp.exit_code != 0
    assert "does not look like aleapp output" in aleapp.output.lower()

    proto = runner.invoke(forensics_cli.forensics, ["decode-protobuf", str(proto_path)])
    assert proto.exit_code != 0
    assert "does not appear to contain a decodable protobuf" in proto.output.lower()


def test_recover_names_a_wal_it_could_not_read(monkeypatch, tmp_path: pathlib.Path) -> None:
    """An unreadable WAL and an empty one are different answers, not one silence.

    The console printed nothing for both, so a WAL that failed validation read as
    "this database had no transactions" — the failure-as-empty defect the engine
    side of this change fixes.
    """
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "bogus.db", 2)
    raw = bytearray(_wal_frames([(1, 1)]))
    raw[0:4] = b"\xde\xad\xbe\xef"
    (tmp_path / "bogus.db-wal").write_bytes(bytes(raw))
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(forensics_cli.forensics, ["recover", str(db)])

    assert result.exit_code == 0, result.output
    line = next(line for line in printed if line.startswith("WAL:"))
    assert "not fully read" in line
    assert "magic" in line
    assert "transaction" not in line, "no transaction count may be invented"


def test_recover_keeps_the_transactions_before_a_torn_frame(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_url_pages(tmp_path / "torn.db", 2)
    (tmp_path / "torn.db-wal").write_bytes(
        wal_fixture.build([(1, 0), (2, 2), (3, 0), (4, 4)], corrupt_frame=2)
    )
    printed: list[str] = []
    monkeypatch.setattr(forensics_cli, "console", _capturing_console(printed))

    result = CliRunner().invoke(forensics_cli.forensics, ["recover", str(db)])

    assert result.exit_code == 0, result.output
    line = next(line for line in printed if line.startswith("WAL:"))
    assert "checksum" in line
    assert "1 transaction(s) before frame 2 kept" in line


def test_the_tui_names_a_wal_it_could_not_read(tmp_path: pathlib.Path) -> None:
    """The panel's answer claimed a complete recovery over a WAL it never read."""
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    db = _database_with_url_pages(tmp_path / "tui-badwal.db", 2)
    raw = bytearray(_wal_frames([(1, 1)]))
    raw[0:4] = b"\xde\xad\xbe\xef"
    (tmp_path / "tui-badwal.db-wal").write_bytes(bytes(raw))
    callback = build_tui_callback(DummyApp())

    result = callback("forensics.recover", {"path": str(db)})

    assert result is not None
    assert result["ok"] is True, result
    assert "WAL was not fully read" in result["message"], result["message"]
    assert "complete" not in result["message"]


def test_the_tui_does_not_call_a_headerless_recovery_complete(
    tmp_path: pathlib.Path,
) -> None:
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    db = tmp_path / "tui-headless.db"
    db.write_bytes(b"\x00" * 4096)
    (tmp_path / "tui-headless.db-wal").write_bytes(
        wal_fixture.build([(1, 1)], page_size=512, page_text=b"https://example.com/headless")
    )
    callback = build_tui_callback(DummyApp())

    result = callback("forensics.recover", {"path": str(db)})

    assert result is not None
    assert result["ok"] is True, result
    assert "header could not be read" in result["message"], result["message"]
    assert "complete" not in result["message"]
