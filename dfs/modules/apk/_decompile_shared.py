from __future__ import annotations

import importlib
import re
from typing import Any

from dfs.core.exceptions import DfsError

ANDROID_NS = "http://schemas.android.com/apk/res/android"

ANDROID_ATTR = f"{{{ANDROID_NS}}}"

SUPPORTED_DECOMPILE_MODES = {"auto", "unpack", "apktool", "jadx", "hybrid"}

TEXT_FILE_SUFFIXES = {
    ".txt",
    ".json",
    ".xml",
    ".html",
    ".js",
    ".properties",
    ".cfg",
    ".conf",
    ".yml",
    ".yaml",
}

ASCII_STRING_RE = re.compile(rb"[ -~]{6,}")

URL_RE = re.compile(r"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+")

HOST_HINT_RE = re.compile(
    r"(?:^|[\s:=\"'])((?:[A-Za-z0-9-]+\.)+(?:com|net|org|io|app|dev|ai|co|in|me|info|biz|edu|gov|xyz|cloud|local))(?:$|[\s/\"'])",
    re.IGNORECASE,
)

SECRET_INDICATOR_RE = re.compile(
    r"(?i)(api[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token|authorization|bearer|password|passwd|secret)[^\n]{0,96}"
)

CERT_PIN_RE = re.compile(r"(?i)(pin[-_ ]?sha256|sha256/)[A-Za-z0-9+/=:_ -]{8,}")


class ApkError(DfsError):
    pass


ANDROGUARD_APK_MODULES: tuple[str, ...] = (
    "androguard.core.bytecodes.apk",  # androguard 3.x
    "androguard.core.apk",  # androguard 4.x
)


def _require_androguard() -> Any:
    """Return the androguard ``APK`` class across supported module layouts.

    androguard 4.x relocated ``APK`` from ``androguard.core.bytecodes.apk`` to
    ``androguard.core.apk``. The legacy path is probed first so existing stubs
    and 3.x installs keep working, then the 4.x layout is used as a fallback.
    """
    for module_name in ANDROGUARD_APK_MODULES:
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            continue
        apk_class = getattr(module, "APK", None)
        if apk_class is not None:
            return apk_class
    raise ApkError("androguard is required (install extras: uv sync --extra apk)")


def manifest_xml_text(manifest: Any) -> str | None:
    """Serialize an androguard manifest element to XML text.

    androguard 3.x returns an object exposing ``toxml()``, while 4.x returns an
    ``lxml.etree._Element`` that must be serialized through lxml.
    """
    if manifest is None:
        return None
    if isinstance(manifest, str):
        return manifest
    toxml = getattr(manifest, "toxml", None)
    if callable(toxml):
        return str(toxml())
    lxml_etree = importlib.import_module("lxml.etree")
    return str(lxml_etree.tostring(manifest, encoding="unicode"))
