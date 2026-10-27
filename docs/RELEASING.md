# Releasing KokertechDFS

A release is built by the same workflow that gates every branch:
`.github/workflows/ci.yml`. Nothing is assembled on a workstation, and no artifact
is published from a commit the gates did not see.

## What a tag produces

Pushing a tag that starts with `v` (for example `v1.3.0`) runs the `release` job
in `.github/workflows/ci.yml` after every other job has passed. It attaches four
assets to the GitHub release:

| Asset | What it is |
|---|---|
| `dfs-<version>-*.whl` | The engine wheel, built by `uv build`; it carries the compiled `dfs.dfs_core` extension. |
| `dfs-<version>.tar.gz` | The source distribution, built by `uv build`. |
| `kokertechdfs-<version>.zip` | The frozen onedir bundle from `packaging/kokertechdfs.spec`: `KokertechDFS.exe` (windowed GUI) and `dfs.exe` (CLI and TUI) sharing one `_internal/` tree. Extract it and run `KokertechDFS.exe` (GUI) or `dfs.exe` (CLI) from the extracted `kokertechdfs` directory. |
| `SHA256SUMS` | One line per asset above: `<sha256>  <file name>`. |

The tag's own commit is what gets built (`ref: ${{ github.ref }}`), and the job
declares `needs` on every gate job, so a red gate means no release rather than a
release nobody checked.

Each frozen `dfs.exe` is asked for `--version` before the bundle is uploaded or
attached, and `scripts/check_bundle_version.py` compares both numbers the line
carries with `[project].version`. A bundle frozen before the version bump answers
`--version` perfectly well — one reporting 1.2.0 once sat in `dist/` beside a
1.3.0 wheel — so answering is not the test; agreeing with `pyproject.toml` is.

## Verifying a download

`SHA256SUMS` is written with LF line endings and no byte-order mark, in the
format `sha256sum` reads. On Linux or macOS, in the directory holding the
downloads:

```bash
sha256sum -c SHA256SUMS
```

On Windows, PowerShell:

```powershell
Get-Content SHA256SUMS | ForEach-Object {
  $hash, $name = $_ -split '\s+', 2
  $actual = (Get-FileHash -Algorithm SHA256 $name).Hash.ToLower()
  if ($actual -ne $hash) { throw "checksum mismatch: $name" }
}
```

A mismatch means the file you have is not the file the workflow hashed. Do not
run it.

## Size ceiling

The frozen bundle is the largest thing users download, and a PySide6 upgrade or
an accidentally bundled dependency tree can double it without anyone deciding
to. `scripts/check_footprint.py:60` sets `MAX_BUNDLE_BYTES` to 1 GiB — a ceiling,
not a target: it sits well above today's bundle and well below "a second copy of
Qt". The `bundle` and `release` jobs both run
`python scripts/check_footprint.py --check` after building, and the check reports
`not built` rather than a pass when `dist/kokertechdfs` is absent.

Raising the ceiling is a deliberate change: edit the constant, say in the commit
message what grew and why, and keep the number in this document true.

## What the gates do not cover

- **No code signing.** Neither executable is signed and no certificate is
  configured; `SHA256SUMS` proves a download matches the build, not who built it.
- **No release from a branch.** Only a `v*` tag triggers the `release` job; a
  branch push uploads the CI artifacts (bandit and coverage reports, and the
  bundle from the `bundle` job) and publishes nothing.
- **The window is started, not driven.** The `bundle` job starts
  `KokertechDFS.exe` with `QT_QPA_PLATFORM=offscreen` and passes when it is still
  running after ten seconds; no window is inspected and no workflow step clicks
  anything.
