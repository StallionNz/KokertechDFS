# Specification: Slim the delivered footprint

**Track type:** `refactor` · **Rank 7** · **Findings:** F-6 (scan report §6, ranked §8.4 #7)
**Confidence: medium** — the report is explicit that the severity of this finding
depends on information the scan could not obtain.

## Overview

The walking tree is roughly **15× larger than the source it contains**:

| Path | Size | Note |
|---|---|---|
| `target/` | 7.6 GB / 12,075 files | cargo build output |
| `.venv/` | 1,020.9 MB / 20,481 files | virtualenv |
| `dist/` | 346.0 MB / 6,452 files | PyInstaller output |
| `build/` | 133.8 MB / 23 files | PyInstaller intermediate |
| `dfs/dfs_core.pdb` | 390.3 MB | Windows debug symbol file |
| `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` | 100.8 MB | **contains two complete predecessor source trees** |
| `.rustbin/{rustc,cargo,rustup}.exe` | 12.2 MB each | vendored toolchain |

`.gitignore` already declares `.rustbin/`, `.scratch/`, `*.pdb`, `*.pyd`,
`*.pcap`, `Modelfile` and `.mcp.json` as local-only — so these are *meant* to be
untracked. **But there is no `.git/` in this working tree**, so tracked-vs-untracked
cannot be established at all. The delivered artifact is what it is.

Report §8.2 records a genuine disagreement here and resolves it in favour of the
failure-injection engineer: **9 GB of `target/` is an annoyance; 100 MB of two
predecessor source trees inside a shipped artifact is a disclosure surface nobody
is watching.** Whatever those trees contain — test fixtures with credential
shapes, an ADR describing an unpatched weakness, a changelog listing an unfixed
vulnerability — ships with this tool regardless of intent. The most reliable way
to leak something is to stop tracking what is inside the box.

So the tarball is handled as its own actionable item and the size reduction is
demoted to housekeeping.

## Goals

1. The predecessor-source archive stops travelling with the product.
2. A deliberate, recorded decision about the 390 MB symbol file.
3. A footprint policy that something enforces, so it does not silently regrow.

## Requirements

- **R1** (F-6): `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` is
  **removed from the working tree** — deleted or relocated outside the project —
  once the merge is confirmed good. **This requires explicit user confirmation:
  it is the only irreversible action in the entire track set** and it is the only
  copy of the pre-merge state.
- **R2** (F-6): before removing it, record what it contained (top-level trees,
  file count) so the decision is auditable and "we deleted a backup" is not a
  mystery later. The T4 predecessor check already read it, which is evidence it
  has been used for its purpose.
- **R3** (F-6): a deliberate decision on `dfs/dfs_core.pdb` — Git LFS, or excluded
  from the release artifact. "It is 390 MB and nobody decided" is the current state.
- **R4** (F-6): re-establishing `.git/` and confirming nothing above is tracked
  would settle the medium-confidence part of this finding. Version control is not
  currently present, so this is a prerequisite worth stating rather than assuming.
- **R5** (F-6): a policy that something checks — at minimum, a documented size
  budget and a CI check (rank 2's packaging job is the natural home) so the
  footprint cannot silently regrow.
- **R6**: bulk trees that are *genuinely* machine output (`target/`, `.venv/`,
  `__pycache__`, `.swp`) are out of scope beyond ensuring they stay ignored. The
  scan counted them and read none of them.

## Non-Functional Requirements

- Do not delete anything that is not reproducible. `target/`, `dist/` and
  `build/` are regenerable; the backup tarball is not.
- No source, fixture or test may be removed by this track.

## Dependencies

- None. Independent. The report ranks it 7 because the harm is speculative
  compared with the correctness findings, not because the tarball is acceptable.

## Acceptance Criteria

- [x] `.scratch/pre-merge-backup/` no longer exists in the working tree — **only after explicit user approval**, with the contents recorded first. Approved and deleted; the contents are recorded in `pre-merge-backup-manifest.txt` (3,636 entries, both predecessor trees, both nested git repositories, size, sha256).
- [x] `ls -l dfs/dfs_core.pdb` → either gone from the release path, or a recorded decision saying why it stays. **Decision: excluded from the release artifact, kept locally** — it is a regenerable symbol file for native crash analysis, the delivered bundle carries no `.pdb`, and `[tool.maturin].exclude` now stops a wheel or sdist from picking it up.
- [x] `du -sh target .venv dist build .scratch .rustbin 2>/dev/null` captured before and after, honest about what was a build output versus a content problem. Before: `target/` 8,207 MiB · `.venv/` 1,040 MiB · `dist/` 346 MiB · `build/` 134 MiB · `.scratch/` 101 MiB · `.rustbin/` 37 MiB. After: `.scratch/` **44K**. Everything except the archive is machine output and was left alone.
- [x] A documented footprint budget plus a check that enforces it (R5). `scripts/check_footprint.py` — 40 MiB source budget, 1 MiB per file with one recorded exception, `.gitignore` coverage of local-only paths, `--check-artifacts` for a built artifact. Run in the CI packaging job; currently 8.3 MiB / 798 files (re-measured on a clean tree — the earlier 8.5 MiB / 855 files included this session's test-run XML scratch, see plan deviation 4).
- [x] `.gitignore` still covers every path removed here, so a fresh checkout does not re-add them. `.scratch/` is declared at `.gitignore:353`.
- [x] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
