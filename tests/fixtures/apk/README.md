# APK manifest fixtures

`manifest_defaults.apk` is a real APK, not a stub: a zip holding a binary
`AndroidManifest.xml` (AXML) and a header-only `classes.dex`. Its manifest declares

```xml
<manifest package="com.example.dfsdefaults"
          android:versionCode="1" android:versionName="1.0">
  <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="27"/>
  <application android:label="Dfs Defaults"/>
</manifest>
```

— and deliberately **neither** `android:allowBackup` **nor**
`android:usesCleartextTraffic`. Both of those default to the vulnerable value
(backup always; cleartext below `targetSdk 28`), so this is the configuration the
APK analysis used to report as clean, because it emitted a finding only for an
attribute the manifest declared.

The manifest is binary because that is what the analysis parses: a hand-written
text manifest would send androguard down its parse-failure path and the test would
prove nothing about the defaulting rule.

Generated deterministically by `build_manifest_defaults_apk.py` (fixed zip
timestamps, sorted member order) and committed, so the detection path has an
input that needs no device, no build tools and no `apktool`:

```bash
./.venv/Scripts/python.exe tests/fixtures/apk/build_manifest_defaults_apk.py
```

The `.apk` is exempted from the `*.apk` rule in `.gitignore` (that rule keeps
downloaded packages and scan output out of the tree) and marked binary in
`.gitattributes` so Git never rewrites its bytes.

`tests/unit/test_apk_manifest_defaults_through_androguard.py` rebuilds the APK
into a temporary directory and fails if any member differs (per member, not per
archive: deflate output follows the zlib the interpreter links, so the 3.12 gate
and the 3.14 venv produce different bytes for identical contents), opens the
committed one through `analyze_apk`, and checks the same findings reach the JSON
`dfs apk analyze --output` writes. It skips when the `apk` extra (androguard) is
not installed, which is why the defaulting rule itself is also pinned on a plain
manifest dict in `tests/unit/test_apk_manifest_defaults.py`.
