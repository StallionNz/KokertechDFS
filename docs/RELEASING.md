# Releasing KokertechDFS

A release is built by the same workflow that gates every branch:
`.github/workflows/ci.yml`. Nothing is assembled on a workstation, and no artifact
is published from a commit the gates did not see.

## What a tag produces

Pushing a tag that starts with `v` (for example `v1.4.0`) runs the `release` job
in `.github/workflows/ci.yml` after every other job has passed. It attaches four
assets to the GitHub release, and the `publish` job then sends the wheel and the
sdist to PyPI (see [Publishing to PyPI](#publishing-to-pypi)).

The four GitHub release assets:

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

The wheel gets the same treatment, one artifact earlier: the `packaging` job
installs `dist/dfs-*.whl` into a throwaway venv and runs
`scripts/check_bundle_version.py --exe <venv>/bin/dfs`, which compares the
console script it just installed. A wheel left in `dist/` from a previous
version installs cleanly and answers `--version`; it is now a failed gate rather
than a log line. `--exe` exits 2 when the script is missing or its output is not
a version line, so "could not measure" is not a pass here either.

## Publishing to PyPI

The `publish` job runs on the same tag, after `release`, and uploads
`dfs-<version>-*.whl` and `dfs-<version>.tar.gz`. There is no API token or
password anywhere: the job mints an OIDC token (`id-token: write`), and PyPI's
trusted publisher for the project checks the claims against what was registered
there. `environment: pypi` in the job is part of that claim — a run that is not
in that environment is not the run PyPI was told to trust.

One-time setup, none of which lives in this repository:

1. Register the project on PyPI (the name `dfs` is unregistered as of
   2026-10-30; if it is taken by the time a release runs, the upload fails with
   PyPI's own message and the name has to be settled before the tag is pushed).
2. Add a **trusted publisher** for it: owner and repository of this checkout,
   workflow file `ci.yml`, environment `pypi`. Nothing else needs to match.
3. Create the `pypi` environment in the repository settings. If it is given
   required reviewers, the upload waits for them — the tag has already built and
   attached the GitHub release by then, so an approval delay publishes nothing
   half-finished.

What the job does, in order: downloads the `release-<tag>` artifact the release
job uploaded (it does not rebuild — a second build would publish bytes no
`SHA256SUMS` line describes), refuses a tag that does not name
`[project].version`, re-checks `SHA256SUMS` against the files it received,
stages only the wheel and the sdist into `dist/pypi/`, attests both with
`actions/attest-build-provenance`, and uploads them. `attestations: true` also
publishes PEP 740 provenance to PyPI, signed with the same identity.

Verify provenance after installing the file, or before:

```bash
gh attestation verify dist/dfs-<version>-*.whl --repo <owner>/<repo>
```

That answers which workflow, commit and run produced the artifact. It proves the
build is attributable, not that the code is safe; the gates and `SHA256SUMS`
cover different questions, and none of the three is a signature by a person.

The attestation step needs artifact attestations to be available for this
repository — public repositories, or a private one on GitHub Enterprise Cloud.
On a private repository without them the step fails and the upload does not run;
it is not skipped, because a release that quietly loses its provenance is the
thing the step exists to prevent.

**A version is published once.** PyPI refuses a second upload of the same file
name, so a re-tagged `v1.4.0` fails at the publish step rather than replacing
what someone may already have installed. Bump the version and tag again.

**Today the wheel is `win_amd64`.** The build runs on `windows-latest` because
the bundle it ships is a Windows build, so no Linux or macOS wheel exists yet;
those platforms install from the sdist (which needs a Rust toolchain) or use the
frozen bundle from the GitHub release.

## Building an artifact by hand

CI builds what gets published; building one locally is for checking a packaging
change, and a hand-built artifact is never the one a release attaches. On this
workstation `uv build` stops before it compiles anything:

```text
Building source distribution...
Running `maturin pep517 write-sdist --sdist-directory ...`
💥 maturin failed
  Caused by: Cargo metadata failed. Do you have cargo in your PATH?
  Caused by: program not found
```

Cargo's directory is on `PATH` here — `command -v cargo` resolves, and a Python
`subprocess.run(["cargo", "--version"])` in the same shell exits 0 — but maturin
still reports it missing when the directory sits thirty-odd entries into a
seventy-one-entry `PATH`. The fix is to put it first for the build, not merely to
have it somewhere in `PATH`:

```bash
export PATH="$(dirname "$(command -v cargo)"):$PATH"
uv build
```

PowerShell:

```powershell
$env:PATH = "$env:USERPROFILE\.cargo\bin;$env:PATH"
uv build
```

`scripts/check_python_floor.py` makes the same prepend in its `build_env()` before
every `uv` call, which is why the 3.12 gate builds the extension where a bare
`uv build` does not. Neither snippet is needed in CI, where the Rust toolchain
step puts `cargo` on `PATH` before `uv` runs.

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
