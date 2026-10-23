"""A native library larger than the scan ceiling is sampled, not dropped.

An APK's main ``.so`` is routinely 10-30 MB (WebView, Flutter, Unity), and the
code-signal scan used to read every candidate entry whole. A ceiling was then
applied to those reads, which removed exactly the large native libraries from
``native_libraries``, ``jni_entry_point_count`` and the URL/secret/code-signal
findings -- with nothing in the result saying so.
"""

from __future__ import annotations

import pathlib
import zipfile

from dfs.modules.apk._code_signals import _ENTRY_SCAN_BYTES, scan_archive_code_signals

#: Head of the fake library: a URL and a JNI entry point, both of which the scan
#: must still find. NUL separates the printable runs ASCII_STRING_RE splits on.
_HEAD = b"http://tracker.example.com/api\x00JNI_OnLoad\x00"


def _apk(path: pathlib.Path, entries: dict[str, bytes]) -> pathlib.Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return path


def test_large_native_library_is_sampled_not_skipped(tmp_path: pathlib.Path) -> None:
    payload = _HEAD + b"A" * (_ENTRY_SCAN_BYTES + 1)
    apk = _apk(tmp_path / "big.apk", {"lib/arm64-v8a/libmonochrome.so": payload})

    out = scan_archive_code_signals(apk)

    libraries = out["native_libraries"]
    assert [item["name"] for item in libraries] == ["libmonochrome.so"]
    assert libraries[0]["abi"] == "arm64-v8a"
    # size_bytes is what the file is; scanned_bytes is how much was read.
    assert libraries[0]["size_bytes"] == len(payload)
    assert libraries[0]["scanned_bytes"] == _ENTRY_SCAN_BYTES
    assert out["stats"]["native_library_count"] == 1
    assert out["stats"]["jni_entry_point_count"] == 1
    assert "lib/arm64-v8a/libmonochrome.so" in out["scanned_files"]
    assert any(item["url"] == "http://tracker.example.com/api" for item in out["urls"])
    # A partial read is an outcome and must be reported as one.
    assert [item["file"] for item in out["truncated_entries"]] == ["lib/arm64-v8a/libmonochrome.so"]
    assert out["stats"]["truncated_entry_count"] == 1


def test_small_native_library_is_read_whole(tmp_path: pathlib.Path) -> None:
    payload = b"\x7fELF" + _HEAD
    apk = _apk(tmp_path / "small.apk", {"lib/x86/libsmall.so": payload})

    out = scan_archive_code_signals(apk)

    libraries = out["native_libraries"]
    assert len(libraries) == 1
    assert libraries[0]["size_bytes"] == len(payload)
    assert libraries[0]["scanned_bytes"] == len(payload)
    assert out["truncated_entries"] == []
    assert out["stats"]["truncated_entry_count"] == 0
