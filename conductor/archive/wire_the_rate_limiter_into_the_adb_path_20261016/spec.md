# Specification: Wire the rate limiter into the ADB path

**Track type:** `bugfix` · **Rank 4** · **Findings:** F-3 (scan report §6, ranked §8.4 #4)

## Overview

`dfs/core/rate_limiter.py` is fully implemented, unit-tested, config-exposed and
documented — and nothing in the product calls it. `dfs/core/config.py` declares
`rate_limit_per_device` and `rate_limit_global`, and the user manual advertises
"Concurrency throttling to protect ADB daemon stability", but the only reference
to the module outside itself is `tests/unit/test_rate_limiter.py`.

An operator who sets `rate_limit_per_device = 1` in `dfs.toml` gets no throttling
and no warning. On a live case that is the difference between a stable ADB daemon
and a wedged one mid-acquisition.

## Intent check (report §8.2 asked for this before wiring)

The scan's own resolution was "verify intent, then wire — check the pre-merge
backup for a call site; if none exists in either predecessor, wire it."

**Checked.** Across all **511 `.py` files** in
`.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` (both predecessor trees,
`Dfs-main/` and `KokerTechDFS/`):

- `rate_limit_per_device` / `rate_limit_global` appear **only** as the config field
  declarations.
- `rate_limit_timeout`, `rate_limit_device`, `rate_limit_global` (the log event
  names) appear **only** inside `rate_limiter.py` itself.
- The module is imported in exactly one place: the test file.
- The other `rate_limit*` hits are unrelated (`_rate_limit(host, rate_limit_per_s)`
  is a separate HTTP-request throttle for threat-intel calls, and
  `rate_limit_hint` is provider metadata).

**Conclusion: no predecessor ever had a production call site.** This is unfinished
wiring, not a deliberate removal, so the correct fix is to wire it — not to delete
the module, the config keys and the manual paragraph.

## Goals

1. The two config keys actually do something.
2. Throttling applies at **one choke point**, so no device operation can bypass it.
3. A throttled operation **fails loudly** rather than silently proceeding — an
   operation that did not run must not look like one that did.

## Requirements

- **R1** (F-3): `AppContext` (`dfs_headless_cli/main.py:41`) constructs the limiter
  from the **loaded config** — `rate_limit_per_device` and `rate_limit_global` —
  not from environment defaults.
- **R2** (F-3): `AdbClient` accepts an optional limiter and acquires from it in
  `run()` (`dfs/core/adb.py:54`) before executing, so every mixin operation
  (`shell`, `pull`, `push`, `install`, `uninstall`, `tcpip`, …) is covered — they
  all funnel through `run([...])`.
- **R3** (F-3): the per-device key comes from the `-s <serial>` argument the call
  sites already pass; operations with no `-s` share a single "global" key rather
  than escaping the limiter.
- **R4** (F-3): a failed acquire raises a typed error naming the limit, so the
  caller cannot mistake a throttled operation for a completed one. The limiter's
  own `rate_limit_global` / `rate_limit_device` warnings continue to be emitted
  through the existing structured logger.
- **R5**: the limiter stays optional (`None` by default) so constructing an
  `AdbClient` directly — as the existing unit tests do — is unchanged.
- **R6**: `run_async` is covered as well, or explicitly documented as an
  outstanding gap with a reason. It must not be silently left out.

## Non-Functional Requirements

- Defaults (10/s per device, 50/s global) must not measurably slow a normal
  acquisition path; the limiter only blocks when a limit is exceeded.
- No new dependency. No behaviour change when no limiter is supplied.

## Dependencies

- None. Independent of every other track (report §8.4: "can run in parallel with
  rank 2 — it touches one choke point and its own unit tests already exist").

## Acceptance Criteria

- [ ] `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs | grep -v rate_limiter.py` → **production call sites present** (previously empty).
- [ ] A test proving an `AdbClient` with a limiter of `per_device_limit=1` refuses or delays the second immediate operation on the same serial.
- [ ] A test proving the serial is read from `-s`, and that two different serials do not share a per-device bucket.
- [ ] A test proving a throttled operation raises rather than returning a result.
- [ ] `./.venv/Scripts/python.exe -m pytest tests/unit/test_rate_limiter.py tests/unit/test_adb.py -q` → exit 0.
- [ ] Full suite still green.
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
