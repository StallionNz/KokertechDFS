# Implementation Plan: Put a total deadline on threat-intel exchanges

**Track:** bound_total_http_deadline_20261025
**Source finding:** NV-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Validate the missing fact

- [x] Read the config defaults for `timeout_s` and every caller that sets it;
      record the effective value in this plan. If it is already small enough that
      a drip-feed ends in bounded time, close the track as not applicable.

## Phase 2: Fix

- [x] Track a deadline with `time.monotonic()` at entry and check it while
      reading chunks, aborting with `HttpError` independently of the per-socket
      timeout.

## Phase 3: Verify

- [x] Re-run the fake-connection test: the call aborts at the deadline.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- A legitimate slow-but-progressing download must not be cut off early; the
  deadline must cover the whole exchange, not one chunk.

## Phase 1 record (2026-10-27): the effective timeout

There are no configuration defaults to read: every call site passes a literal,
and nothing exposes a knob for it.

| Call site | `timeout_s` | `max_attempts` |
|---|---|---|
| `http_get` / `http_post_json` signature default | 20.0 | 3 |
| `wallet.lookup_wallet_address` (balance) | 20.0 | 4 |
| `wallet.list_wallet_transactions` | 20.0 | 4 |
| `ioc.fetch_stix_bundle` | 20.0 | 4 |
| `ioc` TAXII `collections/` | 20.0 | 4 |
| `ioc` TAXII `collections/{id}/objects/` | 25.0 | 4 |
| `cve.query_osv` | 15.0 | 4 |
| `ioc_db` `raw_url` feed | 20.0 | 4 |
| `ioc_db` OTX feed | 20.0 | 4 |
| `booster` Frida server download | 20.0 (default) | 3 (default) |

Backoff: `_sleep_backoff` doubles from 0.5 s with a 10 s cap, and `Retry-After`
is capped at the same 10 s.

So the track is **not** closed as not applicable: 20 s bounds one socket
operation, and a server sending one byte every 19 s never trips it, which leaves
the exchange with no upper bound at all. The worst *legitimate* sequence is
4 x 25 s of socket time plus 3 x 10 s of backoff, i.e. **130 s**.

## Phase 2 record (2026-10-27)

`MAX_EXCHANGE_SECONDS = 300.0` is computed once at the top of `http_get` and
`http_post_json` (`time.monotonic() + MAX_EXCHANGE_SECONDS`, after the cache
check so a cache hit is not subject to it), then checked:

- at the top of every attempt, before a connection is opened — this bounds the
  retry and backoff sequence, not just one attempt;
- before every chunk read in `_read_capped` — this is the drip-feed case, where
  the socket stays alive and each read succeeds.

The refusal is `HttpError("HTTP exchange for <url> exceeded the 300s exchange
deadline")`, so a timed-out feed is a named failure rather than the generic
`HTTP GET failed` or a hang.

300 s is 2.3x the worst legitimate retry sequence above. The second half of this
record used to say it "covers a full 32 MiB body arriving at about 110 KiB/s",
which was arithmetic (32 MiB / 300 s = 109.2 KiB/s) presented as if it were a
typical link speed. It has been measured; see
`## Measurement (2026-10-27): what a real feed delivers`.

## Phase 3 record (2026-10-27)

Pinned by `tests/unit/test_core_http.py`:

- `test_http_exchange_deadline_stops_a_drip_feeding_body` — one byte per call,
  every read succeeding, stops at the deadline. **Red before the fix** (the
  pattern did not match; the call simply kept reading).
- `test_http_exchange_deadline_bounds_the_retry_and_backoff_sequence` — ten
  attempts whose backoff alone is 120 s each end at the deadline. **Red before
  the fix**, with the actual message `HTTP GET failed: example.com/flaky` — the
  generic failure the finding complains about.
- `test_http_exchange_deadline_does_not_cut_a_completing_body` — 200 bytes at
  0.5 s each (100 s) is returned unchanged. This one is a guard, not a red test:
  it passes with and without the deadline, and it exists so a future tightening
  of the constant cannot silently cut slow-but-progressing reads.

- `test_http_exchange_deadline_stops_a_real_drip_feeding_socket` — a loopback
  server sends one byte every 50 ms under a 250 ms socket timeout, so no read
  ever times out and every read makes progress. This is the case a fake models
  badly, because there is no socket to stall on. The call ends at the deadline
  (asserted to land between 0.9x and 1.0 + 1.0 s) and names it.

Run: `pytest tests/unit/test_core_http.py tests/unit/test_wallet_lookup.py
tests/unit/test_ioc_db.py tests/unit/test_intelligence_cve_ioc_vt.py` -> 46
passed, exit 0; `ruff check` and `ruff format --check` clean; `ty check dfs/`
clean.

Re-run 2026-10-27 with the socket test added: `pytest tests/unit/test_core_http.py`
-> 15 passed in 4.31 s, exit 0.

Measured by hand against the same shape (a real loopback socket, one byte every
200 ms, a 0.5 s socket timeout, `MAX_EXCHANGE_SECONDS` lowered to 2.0): the call
raised `HTTP exchange for https://127.0.0.1/drip exceeded the 2s exchange
deadline` after **2.04 s**, and the same server answering a complete body
returned it in 0.02 s. Before the deadline existed the drip test failed on a
message that did not mention a ceiling; without the check the socket test would
run until the byte ceiling (32 MiB at 20 bytes/s, i.e. days), which is why that
red state was demonstrated with the fake rather than by hanging a test run.

## Follow-up (2026-10-27): the ceiling is raisable per exchange

The 300 s value is right for the configured callers and wrong for a link slower
than the ceiling tolerates, and the only way to change it was to edit the module.
That is the same unraisable-ceiling mistake the archive track fixed, so:

- `http_get`, `http_get_json` and `http_post_json` take
  `deadline_s: float | None = None`; `None` resolves to `MAX_EXCHANGE_SECONDS`
  *inside* `_exchange_seconds`, not as a signature default, so the constant stays
  visible and patchable (proved by
  `test_the_default_exchange_deadline_is_the_built_in_ceiling`, which lowers the
  constant to 1 s and watches the refusal name 1 s).
- Zero, negative, `inf` and `nan` are refused with
  `HttpError("HTTP exchange deadline must be a positive number of seconds, got
  …")`: a deadline of zero expires before the first byte, and an infinite one
  would silently remove the bound this track exists to provide. The bound can be
  raised, never removed.
- The refusal message names the configured value (`… exceeded the 900s exchange
  deadline`), so a failure is attributable to the ceiling that was in force.

Pinned by `tests/unit/test_core_http.py`: `test_a_slow_link_can_be_given_a_longer_deadline`
(the same drip aborts at 1 s and completes at 10 s),
`test_an_unusable_deadline_is_refused` (four bad values, both entry points) and
`test_http_get_json_forwards_the_deadline` (the JSON wrapper does not drop it).

## Follow-up (2026-10-27): the intel commands expose it

This section first ended by saying the intel commands expose no timeout option at
all, so a different ceiling only mattered to library call sites. The second half
was wrong: an operator syncing a feed over a slow link is the caller who needs it
most, and they could reach the library only by writing Python.

`intel cve`, `intel cve-risk`, `intel stix`, `intel taxii`, `intel ioc-db-sync`
and `intel reputation` now take `--deadline SECONDS`, forwarded through
`correlate_cves_for_apk_package`, `android_cve_risk_score`,
`load_stix_indicators_from_url`, `load_taxii_indicators` and `sync_ioc_feeds` to
every `http_get` / `http_get_json` / `http_post_json` they reach — including both
requests of a TAXII read and all four feed types of a sync. Omitting the flag
passes `None`, which means the built-in ceiling rather than zero.

`0`, negative, `inf` and `nan` are refused by the option callback with
`Invalid value for '--deadline': must be a positive, finite number of seconds`
(exit 2), so an unusable value stops the command before a feed is opened instead
of surfacing as an `HttpError` mid-read. The rule is duplicated on purpose: the
library guard remains the authority for library callers.

Pinned by `tests/unit/test_intel_cli_commands.py` (all six commands forward the
value, omitting it forwards `None`, four bad values exit 2 before the exchange),
`tests/unit/test_intelligence_cve_ioc_vt.py` (both feed loaders and all three OSV
entry points reach the HTTP layer with it) and `tests/unit/test_ioc_db.py` (all
four feed types of one sync).

## Measurement (2026-10-27): what a real feed delivers

Until now the 300 s constant was justified by "a full 32 MiB body at about
110 KiB/s", which is the constant divided by the byte ceiling (32 MiB / 300 s =
109.2 KiB/s) — a statement about what the ceiling *permits*, not about what a link
delivers. This measures the other side: real intel bodies, fetched through
`dfs.core.http.http_get` / `http_post_json` itself (`timeout_s=30`,
`max_attempts=1`, `cache_ttl_s=0`, default deadline), from this workstation.

| Target | Body | Runs | Rate |
|---|---|---|---|
| `raw.githubusercontent.com/stamparm/ipsum/master/ipsum.txt` (raw IOC list) | 2.11 MiB | 0.91 / 1.36 / 1.92 s | 2,387 / 1,591 / 1,129 KiB/s |
| `attack-stix-data …/mobile-attack.json` (STIX bundle) | 5.81 MiB | 1.86 / 2.33 s | 3,208 / 2,552 KiB/s |
| `attack-stix-data …/ics-attack.json` (STIX bundle) | 5.02 MiB | 1.38 / 1.96 s | 3,729 / 2,625 KiB/s |
| `attack-stix-data …/enterprise-attack.json` | 32 MiB, then refused by the body ceiling | 6.00 / 6.70 s | 5,459 / 4,889 KiB/s |
| `api.osv.dev/v1/query`, 52,270 B response | 52 KB | 1.03 / 1.04 / 1.18 s | — |
| `cti-taxii.mitre.org/taxii2/collections/` (TAXII API root) | — | failed 3/3 after 21.0–21.4 s | — |

What the numbers establish:

- **The slowest real body rate was 1,129 KiB/s, which fills the 32 MiB ceiling in
  29 s.** 300 s is therefore a **10.3x margin** on the slowest link measured, not
  a tight bound. The constant stays at 300 s: the measurement confirms the margin
  rather than arguing for a different one.
- **The largest real feed that fits under the body ceiling is 5.8 MiB**, arriving
  in 1.9–2.3 s. For the intel feeds this tool actually reads, the deadline is two
  orders of magnitude away from binding; the `--deadline` option exists for the
  link, not for the feed.
- **109 KiB/s is a floor the constant permits, not a measured rate** — that is the
  one claim the earlier record got wrong, and every site that repeated it now
  either cites these numbers or drops the figure.

What the measurement does not settle: one workstation on one network path on one
day. A CDN proximity or a TLS-terminating middlebox elsewhere moves these numbers,
so the margin is evidence, not a guarantee — the per-call `deadline_s` remains the
supported way to proceed when a link is worse than this one.

Two findings recorded while measuring, neither fixed here:

- **A real STIX feed can be larger than the body ceiling.** `enterprise-attack`
  is over 32 MiB and is refused with `HTTP response for … exceeds the
  33554432-byte ceiling`, not by the deadline. Raising the deadline would not let
  that feed through; `_MAX_RESPONSE_BYTES` has no knob. That is a separate track.
- **`query_osv` sends a body the live OSV API rejects.** `{"query":
  "com.whatsapp"}` answers `HTTP 400 … {"code":3,"message":"invalid query"}` in
  0.84–1.12 s, while `{"package": {"name": "requests", "ecosystem": "PyPI"}}`
  answers 200 with 52 KB. So `intel cve` cannot currently succeed against
  `api.osv.dev`, and its failure is an `HttpError` rather than a result. Fixing it
  needs a decision about how an Android package maps onto OSV's query schema
  (`package` needs an ecosystem), so it belongs in its own track — it is not a
  deadline problem and no deadline value would change it.
