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
