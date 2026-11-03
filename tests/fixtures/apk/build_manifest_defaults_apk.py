"""Build a real, minimal APK whose manifest declares neither security flag.

The APK analysis reported an absent ``android:allowBackup`` /
``android:usesCleartextTraffic`` as "not vulnerable", because a finding was only
emitted for an attribute the manifest declared. Android's defaults are the
vulnerable values, so the test for that has to run against a manifest that
really lacks the attributes — not a dict the test wrote by hand.

android's manifest is a *binary XML* (AXML) file, so a hand-written text
manifest would not exercise the code under test at all: androguard would fail to
parse it and the analysis would take its "manifest could not be read" branch.
This module therefore emits a genuine AXML document and zips it as
``AndroidManifest.xml``, which is what ``analyze_apk`` parses.

``targetSdkVersion`` is 27 on purpose: cleartext traffic defaults to permitted
below 28, so this APK is the exact configuration that used to report clean.

Run to regenerate the committed fixture:

    ./.venv/Scripts/python.exe tests/fixtures/apk/build_manifest_defaults_apk.py

The output is deterministic (fixed zip timestamps, sorted member order), so a
regeneration that changes a byte is a real change and not a timestamp.
"""

from __future__ import annotations

import pathlib
import struct
import zipfile

#: The committed fixture, next to this script.
FIXTURE_PATH = pathlib.Path(__file__).with_name("manifest_defaults.apk")

PACKAGE = "com.example.dfsdefaults"
MIN_SDK = 21
#: Below 28, so ``usesCleartextTraffic`` defaults to true.
TARGET_SDK = 27

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ANDROID_PREFIX = "android"

# Chunk types from `ResourceTypes.h`.
RES_STRING_POOL_TYPE = 0x0001
RES_XML_TYPE = 0x0003
RES_XML_START_NAMESPACE_TYPE = 0x0100
RES_XML_END_NAMESPACE_TYPE = 0x0101
RES_XML_START_ELEMENT_TYPE = 0x0102
RES_XML_END_ELEMENT_TYPE = 0x0103
RES_XML_RESOURCE_MAP_TYPE = 0x0180

TYPE_STRING = 0x03
TYPE_INT_DEC = 0x10
#: "no index", the sentinel AXML uses for an absent pool entry.
NO_ENTRY = 0xFFFFFFFF
#: UTF-8 pool flag.
UTF8_FLAG = 0x00000100

#: Resource ids the platform assigns to the attribute names this APK declares.
#: androguard reads attribute names from the pool, so the map is not required to
#: parse the document; it is present because a real manifest always carries it.
RESOURCE_IDS = {
    "versionCode": 0x0101021B,
    "versionName": 0x0101021C,
    "minSdkVersion": 0x0101020C,
    "targetSdkVersion": 0x01010270,
    "label": 0x01010001,
}


class _StringPool:
    """The AXML string pool, interned in declaration order."""

    def __init__(self) -> None:
        self._index: dict[str, int] = {}
        self._strings: list[str] = []

    def intern(self, value: str) -> int:
        if value not in self._index:
            self._index[value] = len(self._strings)
            self._strings.append(value)
        return self._index[value]

    def build(self) -> bytes:
        """Serialize as a UTF-8 string pool chunk."""
        offsets: list[int] = []
        data = bytearray()
        for value in self._strings:
            raw = value.encode("utf-8")
            utf16_length = len(value.encode("utf-16-le")) // 2
            if len(raw) > 0x7F or utf16_length > 0x7F:
                raise ValueError(f"fixture strings stay under 128 units: {value!r}")
            offsets.append(len(data))
            # A UTF-8 pool entry carries two length prefixes — the length in
            # UTF-16 code units, then the length in UTF-8 bytes — and the bytes
            # are NUL-terminated.
            data += bytes([utf16_length, len(raw)]) + raw + b"\x00"
        # Character data is padded so the next chunk starts 4-byte aligned.
        while len(data) % 4:
            data += b"\x00"
        # Header (28) + offsets + (no style offsets) then the string bytes.
        strings_start = 28 + 4 * len(self._strings)
        header = struct.pack(
            "<HHIIIIII",
            RES_STRING_POOL_TYPE,
            28,
            strings_start + len(data),
            len(self._strings),
            0,  # styleCount
            UTF8_FLAG,
            strings_start,
            0,  # stylesStart
        )
        return header + b"".join(struct.pack("<I", off) for off in offsets) + bytes(data)


def _chunk(chunk_type: int, header_size: int, body: bytes) -> bytes:
    return struct.pack("<HHI", chunk_type, header_size, 8 + len(body)) + body


#: Every chunk here is a `ResXMLTree_node`: the 8-byte chunk header, a line
#: number and a comment index, then the chunk's own extension.
_NODE_HEADER = struct.pack("<II", 1, NO_ENTRY)


def _namespace_chunk(chunk_type: int, prefix: int, uri: int) -> bytes:
    """A start/end namespace chunk; they differ only in type."""
    return _chunk(chunk_type, 16, _NODE_HEADER + struct.pack("<II", prefix, uri))


def _attribute(name: int, *, value: int, is_string: bool, ns: int = NO_ENTRY) -> bytes:
    """One 20-byte attribute record."""
    data_type = TYPE_STRING if is_string else TYPE_INT_DEC
    raw_value = value if is_string else NO_ENTRY
    return struct.pack(
        "<IIIHBBI",
        ns,
        name,
        raw_value,
        8,  # typedValue size
        0,  # res0
        data_type,
        value,
    )


def _start_element(name: int, attributes: bytes, count: int, ns: int = NO_ENTRY) -> bytes:
    body = _NODE_HEADER + struct.pack(
        "<IIHHHHHH",
        ns,
        name,
        20,  # attributeStart
        20,  # attributeSize
        count,
        0,  # idIndex
        0,  # classIndex
        0,  # styleIndex
    )
    return _chunk(RES_XML_START_ELEMENT_TYPE, 16, body + attributes)


def _end_element(name: int, ns: int = NO_ENTRY) -> bytes:
    return _chunk(RES_XML_END_ELEMENT_TYPE, 16, _NODE_HEADER + struct.pack("<II", ns, name))


def build_android_manifest() -> bytes:
    """Return the binary AndroidManifest.xml this fixture ships."""
    pool = _StringPool()

    # Intern in the order the resource map requires: its entries are the pool
    # indices 0..n-1, so the mapped names must be interned first.
    mapped_names = ("versionCode", "versionName", "minSdkVersion", "targetSdkVersion", "label")
    for name in mapped_names:
        pool.intern(name)
    resource_map = _chunk(
        RES_XML_RESOURCE_MAP_TYPE,
        8,
        b"".join(struct.pack("<I", RESOURCE_IDS[name]) for name in mapped_names),
    )

    android_prefix = pool.intern(ANDROID_PREFIX)
    android_uri = pool.intern(ANDROID_NS)
    tag_manifest = pool.intern("manifest")
    tag_uses_sdk = pool.intern("uses-sdk")
    tag_application = pool.intern("application")
    attr_package = pool.intern("package")
    attr_version_code = pool.intern("versionCode")
    attr_version_name = pool.intern("versionName")
    attr_min_sdk = pool.intern("minSdkVersion")
    attr_target_sdk = pool.intern("targetSdkVersion")
    attr_label = pool.intern("label")
    value_package = pool.intern(PACKAGE)
    value_version_name = pool.intern("1.0")
    value_label = pool.intern("Dfs Defaults")

    manifest_attrs = (
        _attribute(attr_package, value=value_package, is_string=True)
        + _attribute(attr_version_code, value=1, is_string=False, ns=android_uri)
        + _attribute(attr_version_name, value=value_version_name, is_string=True, ns=android_uri)
    )
    sdk_attrs = _attribute(
        attr_min_sdk, value=MIN_SDK, is_string=False, ns=android_uri
    ) + _attribute(attr_target_sdk, value=TARGET_SDK, is_string=False, ns=android_uri)
    # Deliberately no allowBackup and no usesCleartextTraffic.
    application_attrs = _attribute(attr_label, value=value_label, is_string=True, ns=android_uri)

    body = (
        _namespace_chunk(RES_XML_START_NAMESPACE_TYPE, android_prefix, android_uri)
        + _start_element(tag_manifest, manifest_attrs, 3)
        + _start_element(tag_uses_sdk, sdk_attrs, 2)
        + _end_element(tag_uses_sdk)
        + _start_element(tag_application, application_attrs, 1)
        + _end_element(tag_application)
        + _end_element(tag_manifest)
        + _namespace_chunk(RES_XML_END_NAMESPACE_TYPE, android_prefix, android_uri)
    )

    # The file header is a chunk header whose body is the string pool, the
    # resource map and the node list, in that order — the layout
    # `ResXMLTree::setTo` reads: pool first, then the map.
    payload = pool.build() + resource_map + body
    return struct.pack("<HHI", RES_XML_TYPE, 8, 8 + len(payload)) + payload


#: A minimal but valid `classes.dex` (empty class table), so the archive looks
#: like an APK to anything that enumerates its members. It is not executable.
_MINIMAL_DEX = (
    b"dex\n035\x00"
    + struct.pack("<I", 0x00000000)  # checksum
    + b"\x00" * 20  # signature
    + struct.pack("<I", 112)  # file_size
    + struct.pack("<I", 0x70)  # header_size
    + struct.pack("<I", 0x12345678)  # endian_tag
    + struct.pack("<II", 0, 0)  # link_size, link_off
    + struct.pack("<I", 0)  # map_off
    + struct.pack("<II", 0, 0)  # string_ids size/off
    + struct.pack("<II", 0, 0)  # type_ids size/off
    + struct.pack("<II", 0, 0)  # proto_ids size/off
    + struct.pack("<II", 0, 0)  # field_ids size/off
    + struct.pack("<II", 0, 0)  # method_ids size/off
    + struct.pack("<II", 0, 0)  # class_defs size/off
    + struct.pack("<II", 0, 0)  # data size/off
)


def write_fixture(path: pathlib.Path = FIXTURE_PATH) -> pathlib.Path:
    """Write the APK to ``path`` and return it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    members = {
        "AndroidManifest.xml": build_android_manifest(),
        "classes.dex": _MINIMAL_DEX,
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, members[name])
    return path


def main() -> int:
    path = write_fixture()
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
