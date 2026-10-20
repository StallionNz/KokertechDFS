"""Repackage an APK with an embedded frida-gadget for jailed-device injection.

Takes a target APK, decodes it with apktool, embeds
``libfrida-gadget.so`` (x86_64 by default) plus a listen-mode config,
injects a ``System.loadLibrary("frida-gadget")`` call into every
LAUNCHER activity's ``onCreate``, rebuilds, aligns, and re-signs with
the debug keystore. The repacked APK listens on 127.0.0.1:27042 as soon
as it is launched, so frida clients (and ``dfs runtime trace/hook``) can
attach on devices where frida-server cannot run (no root).

Usage::

    python scripts/repackage/with_frida_gadget.py target.apk \
        --out repacked.apk --apktool /path/to/apktool.jar

Requires: JDK 11+, android build-tools (zipalign/apksigner on PATH or
via --build-tools), apktool jar, and the frida-gadget .so matching the
frida client version (auto-downloaded when --gadget-so is omitted).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request

GADGET_URL_TEMPLATE = (
    "https://github.com/frida/frida/releases/download/{version}/"
    "frida-gadget-{version}-android-{abi}.so.xz"
)
GADGET_CONFIG = {
    "interaction": {
        "type": "listen",
        "address": "127.0.0.1",
        "port": 27042,
        "on_port_conflict": "pick-next-port",
        "on_load": "wait",
    }
}
LOAD_LIBRARY_SMALI = (
    '    const-string v0, "frida-gadget"\n\n'
    "    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V\n\n"
)


def _run(cmd: list[str], **kwargs: object) -> None:
    result = subprocess.run(cmd, check=False, **kwargs)  # noqa: S603
    if result.returncode != 0:
        msg = f"command failed ({result.returncode}): {' '.join(cmd)}"
        raise SystemExit(msg)


def frida_client_version() -> str:
    try:
        import frida  # noqa: PLC0415

        return str(frida.__version__)
    except ImportError as e:
        msg = "frida is required in the current Python environment to match gadget version"
        raise SystemExit(msg) from e


def fetch_gadget(version: str, abi: str, dest: pathlib.Path) -> pathlib.Path:
    """Download and decompress the matching frida-gadget .so."""
    import lzma  # noqa: PLC0415

    url = GADGET_URL_TEMPLATE.format(version=version, abi=abi)
    print(f"downloading {url}")
    with urllib.request.urlopen(url) as response:  # noqa: S310
        compressed = response.read()
    dest.write_bytes(lzma.decompress(compressed))
    return dest


def find_launcher_oncreate_smali(decoded: pathlib.Path) -> list[pathlib.Path]:
    """Locate onCreate methods in launcher activities via the manifest smali."""
    manifest = decoded / "AndroidManifest.xml"
    if not manifest.exists():
        msg = f"decoded manifest missing at {manifest}"
        raise SystemExit(msg)
    # apktool decodes the manifest to XML; extract activity names.
    activity_names = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if "<activity" in line and 'android:name="' in line:
            name = line.split('android:name="', 1)[1].split('"', 1)[0]
            if name.startswith("."):
                package = ""
                for pline in manifest.read_text(encoding="utf-8").splitlines():
                    if 'package="' in pline:
                        package = pline.split('package="', 1)[1].split('"', 1)[0]
                        break
                name = package + name
            activity_names.append(name)
    smali_paths: list[pathlib.Path] = []
    for name in activity_names:
        rel = name.replace(".", "/")
        for base in ("smali", "smali_classes2", "smali_classes3"):
            candidate = decoded / base / f"{rel}.smali"
            if candidate.exists():
                smali_paths.append(candidate)
                break
    return smali_paths


def inject_load_library(smali_path: pathlib.Path) -> bool:
    """Insert the loadLibrary call at the top of onCreate (after super call
    or as the first statement). Returns True when a change was made."""
    text = smali_path.read_text(encoding="utf-8")
    if "frida-gadget" in text:
        return False
    marker = ".method protected onCreate(Landroid/os/Bundle;)V"
    if marker not in text:
        return False
    head, sep, rest = text.partition(marker)
    # Skip past the .locals directive (or insert right after the signature).
    lines = rest.split("\n")
    insert_at = 0
    for i, line in enumerate(lines):
        if line.strip().startswith(".locals"):
            insert_at = i + 1
            break
    lines.insert(insert_at, "\n" + LOAD_LIBRARY_SMALI.rstrip("\n"))
    smali_path.write_text(head + sep + "\n".join(lines), encoding="utf-8")
    return True


def add_internet_permission(decoded: pathlib.Path) -> bool:
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    if "android.permission.INTERNET" in text:
        return False
    text = text.replace(
        "<application",
        '<uses-permission android:name="android.permission.INTERNET"/>\n    <application',
        1,
    )
    manifest.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=pathlib.Path, help="target APK to repackage")
    parser.add_argument("--out", type=pathlib.Path, required=True, help="output APK path")
    parser.add_argument("--abi", default="x86_64", help="gadget ABI (default x86_64)")
    parser.add_argument("--gadget-so", type=pathlib.Path, help="pre-downloaded gadget .so")
    parser.add_argument("--apktool", type=pathlib.Path, help="path to apktool jar")
    parser.add_argument(
        "--build-tools", type=pathlib.Path, help="android build-tools dir (zipalign/apksigner)"
    )
    parser.add_argument(
        "--keystore", type=pathlib.Path, help="signing keystore (default ~/.android/debug.keystore)"
    )
    args = parser.parse_args()

    apk = args.apk.resolve()
    if not apk.exists():
        raise SystemExit(f"input APK not found: {apk}")

    java = shutil.which("java")
    if java is None:
        raise SystemExit("java not found on PATH; install JDK 11+")
    java = java

    workdir = pathlib.Path(tempfile.mkdtemp(prefix="dfs-gadget-"))
    decoded = workdir / "decoded"
    try:
        apktool = args.apktool
        if apktool is None:
            apktool = workdir / "apktool.jar"
            print("downloading apktool...")
            url = (
                "https://github.com/iBotPeaches/Apktool/releases/download/v2.9.3/apktool_2.9.3.jar"
            )
            with urllib.request.urlopen(url) as response:  # noqa: S310
                apktool.write_bytes(response.read())

        print("decoding...")
        _run(["java", "-jar", str(apktool), "d", "-f", "-o", str(decoded), str(apk)])

        gadget_so = args.gadget_so
        if gadget_so is None:
            version = frida_client_version()
            gadget_so = workdir / "gadget.so"
            fetch_gadget(version, args.abi, gadget_so)
        lib_dir = decoded / "lib" / args.abi
        lib_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gadget_so, lib_dir / "libfrida-gadget.so")

        config_dir = decoded / "assets"
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "libfrida-gadget.config").write_text(
            json.dumps(GADGET_CONFIG, indent=2), encoding="utf-8"
        )

        injected = 0
        for smali in find_launcher_oncreate_smali(decoded):
            if inject_load_library(smali):
                injected += 1
        print(f"injected loadLibrary into {injected} launcher activity(ies)")
        if injected == 0:
            print("WARNING: no launcher smali found; gadget will not auto-load", file=sys.stderr)

        if add_internet_permission(decoded):
            print("added INTERNET permission (required for the gadget listen socket)")

        print("building...")
        unsigned = workdir / "repacked-unsigned.apk"
        _run(["java", "-jar", str(apktool), "b", "-o", str(unsigned), str(decoded)])

        build_tools = args.build_tools
        zipalign = "zipalign" if build_tools is None else str(build_tools / "zipalign.exe")
        apksigner = "apksigner" if build_tools is None else str(build_tools / "apksigner.bat")
        aligned = workdir / "repacked-aligned.apk"
        _run([zipalign, "-f", "4", str(unsigned), str(aligned)])

        keystore = args.keystore or (pathlib.Path.home() / ".android" / "debug.keystore")
        if not keystore.exists():
            raise SystemExit(f"keystore not found: {keystore} (create with keytool)")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        _run(
            [
                apksigner,
                "sign",
                "--ks",
                str(keystore),
                "--ks-pass",
                "pass:android",
                "--key-pass",
                "pass:android",
                "--out",
                str(args.out.resolve()),
                str(aligned),
            ]
        )
        print(f"signed repacked APK written to {args.out.resolve()}")
        print("launch it on the device, then attach: dfs runtime trace <package> --class ...")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
