"""Owner-only snapshot keys and flat-memory snapshot copies.

The two specs that name this file are
``restrict_snapshot_key_permissions_20261025`` (SEC-2) and
``stream_unencrypted_snapshot_20261025`` (SEC-8). Their behaviours also have
end-to-end coverage in ``test_messaging_snapshot_network_malware.py``; the tests
here pin the two *mechanisms* the specs describe — the mode the key descriptor is
created with, and the peak allocation of the copy — which an end-to-end
assertion cannot see.
"""

from __future__ import annotations

import os
import pathlib
import stat
import tracemalloc

import pytest

import dfs.core.security as security_module
import dfs.modules.forensics.snapshot as snapshot_module


class _Devices:
    """A device whose ``pull`` streams, so the fixture copy is not the peak."""

    def __init__(self, fixture: pathlib.Path) -> None:
        self._fixture = fixture

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        # ``copyfileobj``, not ``copyfile``: a test that patches ``copyfile`` to
        # fail must reach the copy under test, not die in the fake's pull. It
        # also streams, so this fake is never the allocation peak.
        with self._fixture.open("rb") as source, local_path.open("wb") as destination:
            snapshot_module.shutil.copyfileobj(source, destination)

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        return ""

    def has_root(self, serial: str) -> bool:
        return True


def _snapshot(tmp_path: pathlib.Path, *, encrypt: bool, output: pathlib.Path) -> pathlib.Path:
    fixture = tmp_path / "device-snapshot.tar"
    fixture.write_bytes(b"tar")
    return snapshot_module.create_snapshot(
        _Devices(fixture),  # type: ignore[arg-type]
        "SER",
        output_path=output,
        paths=["/data/system"],
        encrypt=encrypt,
    )


def test_snapshot_key_mode_is_applied_at_creation(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The key must never exist at the umask default, even briefly.

    Checking the final mode cannot tell "created 0600" from "created 0644, then
    chmod'd": both end owner-only, and the second leaves a readable window. This
    records the flags and mode the key descriptor was opened with, which is the
    property the spec asks for, and it holds on Windows too, where ``chmod`` has
    no POSIX bits to narrow.
    """
    opened: list[tuple[str, int, int]] = []
    real_open = os.open

    def recording_open(path, flags, mode=0o777, *, dir_fd=None):  # type: ignore[no-untyped-def]
        opened.append((str(path), flags, mode))
        if dir_fd is None:
            return real_open(path, flags, mode)
        return real_open(path, flags, mode, dir_fd=dir_fd)

    # The owner-only writer lives in dfs.core.security so the snapshot key and
    # the examiner signing key share one implementation; patch it where it is.
    monkeypatch.setattr(security_module.os, "open", recording_open)

    output = tmp_path / "snap.tar"
    _snapshot(tmp_path, encrypt=True, output=output)

    key_path = output.with_suffix(output.suffix + ".key")
    key_calls = [entry for entry in opened if entry[0].endswith(".key")]
    assert len(key_calls) == 1, opened

    _, flags, mode = key_calls[0]
    assert mode == 0o600, f"key created with mode {oct(mode)}"
    assert flags & os.O_CREAT and flags & os.O_WRONLY
    # Without O_BINARY a Windows descriptor rewrites any 0x0a byte in the random
    # key as 0x0d 0x0a, leaving a key AES-GCM will refuse.
    if hasattr(os, "O_BINARY"):
        assert flags & os.O_BINARY

    assert key_path.is_file()
    assert len(key_path.read_bytes()) == 32
    if os.name == "posix":
        assert stat.S_IMODE(key_path.stat().st_mode) & 0o077 == 0


def test_snapshot_streams_a_large_archive_with_flat_memory(
    tmp_path: pathlib.Path,
) -> None:
    """A 32 MiB snapshot must not be materialised to copy it.

    ``write_bytes(read_bytes())`` peaks at the archive's size, and a real
    ``/data`` snapshot is routinely gigabytes: the copy is the step that runs out
    of memory after the device-side archive was already built and pulled.
    """
    size = 32 * 1024 * 1024
    fixture = tmp_path / "device-snapshot.tar"
    with fixture.open("wb") as handle:
        handle.truncate(size)

    output = tmp_path / "snap.tar"
    tracemalloc.start()
    try:
        result = snapshot_module.create_snapshot(
            _Devices(fixture),  # type: ignore[arg-type]
            "SER",
            output_path=output,
            paths=["/data/system"],
            encrypt=False,
        )
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert result == output
    assert output.stat().st_size == size
    assert peak < 4 * 1024 * 1024, f"copying {size} bytes peaked at {peak} bytes"


def test_a_failed_snapshot_leaves_no_metadata_behind(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sidecar must not describe a snapshot that was never written.

    ``.meta.json`` was written before the archive was copied, so a failed copy
    left a directory that still listed a snapshot — the failure expressed as a
    record rather than as a failure.
    """
    fixture = tmp_path / "device-snapshot.tar"
    fixture.write_bytes(b"tar")
    output = tmp_path / "snap.tar"
    meta_path = output.with_suffix(output.suffix + ".meta.json")

    def failing_copy(src, dst, *args, **kwargs):  # type: ignore[no-untyped-def]
        pathlib.Path(dst).write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(snapshot_module.shutil, "copyfile", failing_copy)

    with pytest.raises(OSError, match="disk full"):
        snapshot_module.create_snapshot(
            _Devices(fixture),  # type: ignore[arg-type]
            "SER",
            output_path=output,
            paths=["/data/system"],
            encrypt=False,
        )

    assert not output.exists(), "a partial snapshot was left at the final path"
    assert not meta_path.exists(), "a sidecar described a snapshot that was never written"
