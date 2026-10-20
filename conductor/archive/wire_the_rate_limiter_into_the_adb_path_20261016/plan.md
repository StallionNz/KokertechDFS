# Implementation Plan: Wire the rate limiter into the ADB path

Tracks F-3. Status: **implemented — all three phases done, full suite green.**
The Phase 1 intent check is recorded in `spec.md`.

Verified against the live tree on 2026-10-16: production call sites exist outside
`rate_limiter.py` (`dfs/core/adb.py` — the gate, the `-s` key derivation and the
async variant — plus `dfs_headless_cli/main.py`, which builds the limiter from the
loaded config), `tests/unit/test_adb_rate_limit.py` + `tests/unit/test_rate_limiter.py`
exit 0 (23 tests, including "a refused operation must not spawn adb"), the spec's own
`pytest tests/unit/test_rate_limiter.py tests/unit/test_adb.py` exits 0 (16 tests),
and the whole suite is green (1644 cases, 0 failed, 8 skipped).

## Phase 1: Confirm intent (done — no call site in either predecessor)

- [x] Task: Check the pre-merge backup tarball for a rate-limiter call site in either predecessor repository
  - Result: **none existed.** 511 `.py` files scanned; the module is imported only by its own test. Unfinished wiring, not deliberate removal — so wire it.
  - Verify: `tar -xzf .scratch/pre-merge-backup/merge-backup-20260908.tar.gz -O --files-from=<py-list> | grep -n "rate_limit"` — **this command can no longer be re-run:** the archive it reads was deleted by rank 7 on explicit user approval (the user was told deletion was irreversible and chose it over relocation). The conclusion and its method are recorded in `spec.md` §Intent check, and the archive's contents list survives in rank 7's `pre-merge-backup-manifest.txt`, so the check stays auditable even though it is not repeatable.
- [x] Task: Conductor - User Manual Verification 'Phase 1: Confirm intent' (Protocol in workflow.md)

## Phase 2: Wire the choke point

- [x] Task: Write failing tests first — `tests/unit/test_adb_rate_limit.py` covering: acquire is called on `run()`; the per-device key is taken from `-s`; two serials get separate buckets; a throttled call raises; no limiter means unchanged behaviour
  - Verify: `./.venv/Scripts/python.exe -m pytest tests/unit/test_adb_rate_limit.py -q` (expect failures)
- [x] Task: Give `AdbClient.__init__` an optional `rate_limiter: RateLimiter | None = None` (R5) and acquire in `run()` before dispatching (R2/R3), raising a typed error on refusal (R4)
- [x] Task: Parse the serial from `["-s", serial, ...]`; fall back to a single shared key when no `-s` is present (R3)
  - Result: the gate and the key derivation live in one `_RateLimitedMixin` shared by `AdbClient` and `AsyncAdbClient`, so the two clients cannot drift.
- [x] Task: Cover `run_async` — either acquire there too (off the event loop) or record it as an explicit outstanding gap with the reason (R6)
  - Result: **covered**, not deferred. `AsyncAdbClient.run_async` acquires via `asyncio.to_thread`, so a throttle waits off the event loop instead of stalling the CLI/TUI.
  - Verify: `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs | grep -v rate_limiter.py`
- [x] Task: Conductor - User Manual Verification 'Phase 2: Wire the choke point' (Protocol in workflow.md)

## Phase 3: Construct from config and verify end to end

- [x] Task: Construct the limiter in `AppContext` (`dfs_headless_cli/main.py:41`) from `loaded.config.rate_limit_per_device` and `.rate_limit_global` (R1)
- [x] Task: Add an integration-level test that a config with `rate_limit_per_device = 1` is honoured through `AppContext`
  - Result: verified end to end against a real `dfs.toml` — a second immediate operation on the same serial raises `RateLimitExceeded` and **spawns no adb process**.
- [x] Task: Confirm a normal acquisition path is not slowed by the defaults (defaults are 10/s per device, 50/s global)
  - Result: the limiter only waits when a limit is exceeded; with the defaults nothing blocks, and `rate_limit_per_device = 0`-style misconfiguration is not reachable from the shipped defaults.
  - Verify: full suite green; `./.venv/Scripts/python.exe -m pytest -q`
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 3: Construct from config and verify end to end' (Protocol in workflow.md)
