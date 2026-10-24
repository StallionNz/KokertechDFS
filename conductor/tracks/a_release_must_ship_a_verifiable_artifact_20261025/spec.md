# Feature Specification: Produce a checksummed release artifact from a tag

## Overview

`.github/workflows/ci.yml:22` triggers only on `push`, `pull_request` and `workflow_dispatch`. The two `uv build` steps leave their output on the runner, and the only uploaded artifacts are the bandit report and `coverage.xml`; no step writes a checksum, signs an executable or attaches anything to a release. Cutting a version therefore means building by hand, and a downloaded bundle cannot be distinguished from a locally modified one.

## Goals

- A tag produces an immutable, checksummed set of artifacts built by the same gates as the branch, with the checksum published beside them.

## Scope

**In:** `.github/workflows/ci.yml` (a tag-triggered release job) and the release documentation.
**Out:** code signing certificates, which need a maintainer decision and a secret.

## Acceptance criteria

- [ ] Pushing a `v*` tag builds wheel, sdist and bundle and uploads them with a `SHA256SUMS` file.
- [ ] A fresh download of each artifact matches its `SHA256SUMS` entry.
- [ ] The job fails if any gate in the normal CI path fails.
