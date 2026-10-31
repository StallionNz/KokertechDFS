from __future__ import annotations

import pathlib
import zipfile
from pathlib import PurePosixPath
from typing import IO

#: Ceiling for one extracted member. Real APKs carry 10-30 MB native libraries,
#: so this leaves room for them and still refuses a declared-gigabyte entry
#: before it is written.
MAX_EXTRACT_ENTRY_BYTES = 512 * 1024 * 1024
#: Total bytes one extraction may write. Names were already validated; without
#: this, a crafted archive could still fill the volume the case lives on.
MAX_EXTRACT_TOTAL_BYTES = 4 * 1024 * 1024 * 1024
#: Members one extraction may create. The byte ceilings above do not bound
#: this: an empty file or directory costs zero bytes against either budget, so
#: a few kilobytes of central directory can ask for millions of inodes. Checked
#: before each member is written.
#:
#: 100,000 is a judgement, not a measurement: it sits well above the entry count
#: of a large APK and low enough that a flood stops before the volume is full.
#: A caller that legitimately needs more passes ``max_entries`` explicitly —
#: the USB backup extractor does, with its own ceiling.
MAX_EXTRACT_ENTRIES = 100_000

_COPY_CHUNK_BYTES = 1024 * 1024

#: Win32 reserves these names at open time, so a member called ``NUL`` or
#: ``CON.txt`` addresses a device rather than a file, after the containment
#: check has already accepted the path.
_WINDOWS_DEVICE_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"COM{index}" for index in range(1, 10)}
    | {f"LPT{index}" for index in range(1, 10)}
)


def validate_user_path_text(raw: str, *, label: str = "path") -> str:
    text = raw.strip()
    if not text:
        raise ValueError(f"{label} cannot be empty")
    if any(ord(ch) < 32 for ch in text):
        raise ValueError(f"{label} contains control characters")
    return text


def validate_relative_component(raw: str, *, label: str) -> str:
    text = validate_user_path_text(raw, label=label)
    if text in {".", ".."}:
        raise ValueError(f"{label} cannot be '.' or '..'")
    if "/" in text or "\\" in text:
        raise ValueError(f"{label} must not contain path separators")
    return text


def safe_record_name(value: str) -> str:
    """Return *value* as a single safe filename component.

    An SSID, a BSSID, a package name or an ADB-over-TCP serial (``host:port``) is
    chosen by the network or the device, not by us. Interpolated raw into a case
    filename, a separator made ``case_output_path`` reject the name and a ``:``
    made Windows reject the write — after the action had already run, so the
    record the case needed was the thing that failed to be written.

    Non-alphanumerics other than ``-`` and ``_`` become ``_``, and a value that
    cleans down to nothing becomes ``value`` rather than an empty component.
    """
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)
    return cleaned.strip("_") or "value"


def ensure_child_path(
    base_dir: pathlib.Path, target_path: pathlib.Path, *, label: str = "path"
) -> pathlib.Path:
    base_resolved = base_dir.resolve()
    target_resolved = target_path.resolve()
    try:
        target_resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"{label} escapes the expected base directory") from exc
    return target_resolved


def _member_name_text(member_name: str) -> str:
    """Return the member name with separators normalised, and *not* stripped.

    ``validate_user_path_text`` strips, which erased exactly the trailing space
    ``_reject_windows_hostile_component`` refuses: ``assets/x `` came back as
    ``assets/x`` — the path of a *different* member — after the check had run on
    the already-stripped text, so the caller got a silent overwrite instead of a
    refusal.
    """
    if not member_name.strip():
        raise ValueError("archive member cannot be empty")
    if any(ord(ch) < 32 for ch in member_name):
        raise ValueError("archive member contains control characters")
    return member_name.replace("\\", "/")


def validate_archive_member(member_name: str) -> PurePosixPath:
    stripped = member_name.strip()
    if stripped.startswith(("/", "\\")):
        raise ValueError(f"Unsafe archive member path: {member_name}")
    if len(stripped) >= 2 and stripped[1] == ":" and stripped[0].isalpha():
        raise ValueError(f"Unsafe archive member path: {member_name}")
    # ``..`` is rejected as a *component* below, not as a substring: a file
    # legitimately named ``a..b.js`` must still unpack, and the component check
    # plus ``ensure_child_path`` are what actually stop traversal.
    normalized = _member_name_text(member_name)
    pure = PurePosixPath(normalized)
    if pure.is_absolute():
        raise ValueError(f"Unsafe archive member path: {member_name}")
    if any(part in {"", ".", ".."} for part in pure.parts):
        raise ValueError(f"Unsafe archive member path: {member_name}")
    if pure.parts and ":" in pure.parts[0]:
        raise ValueError(f"Unsafe archive member path: {member_name}")
    for part in pure.parts:
        _reject_windows_hostile_component(part, member_name)
    return pure


def _reject_windows_hostile_component(part: str, member_name: str) -> None:
    """Refuse a component Win32 would not store as the name it appears to be.

    Two families, both checked here because both are decided at *open* time,
    after ``ensure_child_path`` has resolved the destination:

    * ``CON``/``NUL``/``AUX``/``PRN``, ``COM1``-``COM9`` and ``LPT1``-``LPT9``
      address devices, and the reserved name applies to the stem (``NUL.txt``
      is still the device), so a member reported as extracted can leave nothing
      on disk or swallow the write.
    * A component ending in a dot or a space is normalised away, so ``evidence``
      and ``evidence.`` land on one path and the second member silently
      replaces the first while the result lists both.
    """
    stem = part.split(".", 1)[0].upper()
    if stem in _WINDOWS_DEVICE_NAMES:
        raise ValueError(
            f"Unsafe archive member path: {member_name} "
            f"(component {part!r} is a Windows device name)"
        )
    if part != part.rstrip(". "):
        raise ValueError(
            f"Unsafe archive member path: {member_name} "
            f"(component {part!r} ends with a dot or space)"
        )


def copy_entry_bounded(
    source: IO[bytes],
    destination: IO[bytes],
    *,
    label: str,
    declared_bytes: int | None = None,
    max_entry_bytes: int = MAX_EXTRACT_ENTRY_BYTES,
    max_total_bytes: int = MAX_EXTRACT_TOTAL_BYTES,
    total_so_far: int = 0,
) -> int:
    """Copy one archive member to disk within the extraction ceilings.

    Shared by every extractor that writes archive members (zip for APKs, tar for
    device backups) so a second format cannot be added without the bound. The
    declared size is checked before anything is written, and the read is counted
    as it goes, so a header that understates the real size is still bounded.

    Args:
        source: The member's readable stream.
        destination: The file opened for the member.
        label: The member name, used in the error messages.
        declared_bytes: Size from the archive index, when the format has one.
        max_entry_bytes: Ceiling for this member.
        max_total_bytes: Ceiling for the whole extraction.
        total_so_far: Bytes already written for the other members.

    Returns:
        The number of bytes written for this member.

    Raises:
        ValueError: The member declares or produces more than
            ``max_entry_bytes``, or the extraction would pass
            ``max_total_bytes``. No chunk over either limit is written.
    """
    if declared_bytes is not None and declared_bytes > max_entry_bytes:
        raise ValueError(
            f"archive member {label!r} declares {declared_bytes} bytes, "
            f"over the {max_entry_bytes}-byte ceiling"
        )
    written = 0
    while chunk := source.read(_COPY_CHUNK_BYTES):
        if written + len(chunk) > max_entry_bytes:
            raise ValueError(
                f"archive member {label!r} exceeds the {max_entry_bytes}-byte ceiling when read"
            )
        if total_so_far + written + len(chunk) > max_total_bytes:
            raise ValueError(f"archive exceeds the {max_total_bytes}-byte extraction budget")
        written += len(chunk)
        destination.write(chunk)
    return written


def safe_extract_zip(
    archive: zipfile.ZipFile,
    output_dir: pathlib.Path,
    *,
    max_entry_bytes: int = MAX_EXTRACT_ENTRY_BYTES,
    max_total_bytes: int = MAX_EXTRACT_TOTAL_BYTES,
    max_entries: int = MAX_EXTRACT_ENTRIES,
) -> list[pathlib.Path]:
    """Extract *archive* under *output_dir* within the given bounds.

    Raises:
        ValueError: A member escapes the output directory, or the archive asks
            for more than ``max_entry_bytes`` in one member,
            ``max_total_bytes`` in total, or ``max_entries`` members. The
            declared size is checked before the entry is written, and the read
            is counted as it goes, so a central directory that understates the
            real size is still bounded. The entry count is checked before each
            member is written, because an empty file or directory costs
            nothing against either byte budget.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[pathlib.Path] = []
    total = 0
    for info in archive.infolist():
        if len(extracted) >= max_entries:
            raise ValueError(
                f"archive offers more than the {max_entries}-member ceiling "
                f"(at {info.filename!r}); nothing beyond it was written"
            )
        declared = int(info.file_size or 0)
        if declared > max_entry_bytes:
            raise ValueError(
                f"archive member {info.filename!r} declares {declared} bytes, "
                f"over the {max_entry_bytes}-byte ceiling"
            )
        member_path = validate_archive_member(info.filename)
        destination = ensure_child_path(
            output_dir, output_dir / pathlib.Path(*member_path.parts), label="archive member"
        )
        if info.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            extracted.append(destination)
            continue
        if total >= max_total_bytes:
            raise ValueError(f"archive exceeds the {max_total_bytes}-byte extraction budget")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info, "r") as source, destination.open("wb") as handle:
            total += copy_entry_bounded(
                source,
                handle,
                label=info.filename,
                declared_bytes=declared,
                max_entry_bytes=max_entry_bytes,
                max_total_bytes=max_total_bytes,
                total_so_far=total,
            )
        extracted.append(destination)
    return extracted
