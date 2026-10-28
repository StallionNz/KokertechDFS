import csv
import json
import os

import pytest


def test_write_json_and_csv(tmp_path) -> None:
    from dfs.core.serialize import write_csv, write_json

    jp = tmp_path / "a" / "x.json"
    write_json(jp, {"b": 2})
    assert json.loads(jp.read_text(encoding="utf-8")) == {"b": 2}

    cp = tmp_path / "a" / "x.csv"
    write_csv(cp, [{"a": 1, "b": 2}, {"b": 3}])
    text = cp.read_text(encoding="utf-8")
    assert "a" in text and "b" in text


def test_write_json_publishes_atomically(tmp_path, monkeypatch) -> None:
    """A failed write must leave the previous case record intact, with no debris.

    ``case_manifest.json`` is the case record: the report, ``report integrity``
    and the GUI's manifest viewer all read it back. Replacing it in place means an
    interrupted write (crash, power loss, kill during a long extraction) leaves
    invalid JSON where the case used to be, and the next open raises
    ``JSONDecodeError`` on the operator's own evidence.
    """
    from dfs.core.serialize import write_json

    target = tmp_path / "case_manifest.json"
    write_json(target, {"case_id": "CASE-1", "artifacts": []})
    original = target.read_bytes()

    def crash_while_publishing(source, destination):  # noqa: ANN001 - mirrors os.replace
        raise OSError("simulated crash between writing and publishing")

    monkeypatch.setattr(os, "replace", crash_while_publishing)
    with pytest.raises(OSError):
        write_json(target, {"case_id": "CASE-1", "artifacts": [{"artifact_id": "artifact-0001"}]})

    assert target.read_bytes() == original, "the previous case record must survive"
    assert list(tmp_path.iterdir()) == [target], "a temporary file was left behind"


def test_write_json_does_not_touch_the_target_when_serialization_fails(tmp_path) -> None:
    """Serialization happens before the target is opened, so a bad payload is inert."""
    from dfs.core.serialize import write_json

    target = tmp_path / "case_manifest.json"
    write_json(target, {"case_id": "CASE-1"})
    original = target.read_bytes()

    class Unserializable:
        pass

    with pytest.raises(TypeError):
        write_json(target, {"case_id": "CASE-1", "bad": Unserializable()})

    assert target.read_bytes() == original
    assert list(tmp_path.iterdir()) == [target]


def test_write_csv_neutralises_formula_cells(tmp_path) -> None:
    """A cell that starts a formula must open as text, not as code.

    Every CSV this engine writes carries attacker-controlled text — an SMS body,
    a contact name, a Wi-Fi SSID, a file name from the device. Excel, LibreOffice
    and Sheets all evaluate a cell whose first character is ``=``, ``+``, ``-``,
    ``@``, a tab or a CR, so an evidence row such as ``=cmd|'/C calc'!A1`` runs on
    the analyst's workstation the moment the export is double-clicked. Prefixing
    the apostrophe is the documented mitigation (OWASP CSV injection): the cell is
    still the exact evidence text, it just cannot begin an expression.
    """
    from dfs.core.serialize import write_csv

    hostile = [
        "=1+1",
        "+1+1",
        "-2+3+cmd|' /C calc'!A1",
        "@SUM(A1:A9)",
        "\tpayload",
        "\rpayload",
    ]
    target = tmp_path / "sms.csv"
    write_csv(target, [{"body": value, "=header": "x"} for value in hostile])

    with target.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert [row["body"] for row in rows] == ["'" + value for value in hostile]
    assert list(rows[0]) == ["body", "'=header"], "the header cell must not start a formula"


def test_write_csv_leaves_plain_and_numeric_cells_alone(tmp_path) -> None:
    """The guard must not turn evidence into text: a signed number stays a number."""
    from dfs.core.serialize import write_csv

    target = tmp_path / "rows.csv"
    write_csv(
        target,
        [
            {"offset": -5, "signed": "-5", "positive": "+5", "entropy": 7.5},
            {"offset": -6, "signed": "-0.25", "positive": "+0.25", "entropy": 0.0},
            {"offset": 0, "signed": "plain", "positive": "1912", "entropy": 1.0},
        ],
    )

    with target.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert [row["offset"] for row in rows] == ["-5", "-6", "0"]
    assert [row["signed"] for row in rows] == ["-5", "-0.25", "plain"]
    assert [row["positive"] for row in rows] == ["+5", "+0.25", "1912"]
    assert [row["entropy"] for row in rows] == ["7.5", "0.0", "1.0"]


def test_write_csv_publishes_atomically(tmp_path, monkeypatch) -> None:
    """A failed export must leave the previous report file, with no debris."""
    from dfs.core.serialize import write_csv

    target = tmp_path / "evidence.csv"
    write_csv(target, [{"artifact": "a"}])
    original = target.read_bytes()

    def crash_while_publishing(source, destination):  # noqa: ANN001 - mirrors os.replace
        raise OSError("simulated crash between writing and publishing")

    monkeypatch.setattr(os, "replace", crash_while_publishing)
    with pytest.raises(OSError):
        write_csv(target, [{"artifact": "b"}, {"artifact": "c"}])

    assert target.read_bytes() == original, "the previous export must survive"
    assert list(tmp_path.iterdir()) == [target], "a temporary file was left behind"
