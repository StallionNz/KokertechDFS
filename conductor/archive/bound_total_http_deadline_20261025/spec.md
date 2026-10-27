# Feature Specification: Put a total deadline on threat-intel exchanges

## Overview

`dfs/core/http.py` constructs `http.client.HTTPSConnection(host, timeout=timeout_s, context=ctx)`, which applies `timeout_s` to connect and to each read. A server that sends one byte just under the timeout holds the exchange open without ever tripping it.

**Validated 2026-10-27.** The timeout is not read from configuration: every call site passes a literal. `http_get` and `http_post_json` default to 20 s with three attempts; the wallet and intel callers pass 15, 20 or 25 s with four attempts, and backoff is capped at 10 s. So 20 s bounds one socket operation and never the call, and the impact is real — a drip-feed had no upper bound at all. The worst *legitimate* exchange is 4 x 25 s of socket time plus 3 x 10 s of backoff, i.e. 130 s. The full table is in the plan's `## Phase 1 record (2026-10-27)`.

Closed 2026-10-27: `MAX_EXCHANGE_SECONDS` (300 s) is checked at the top of every attempt and before every chunk read, and the refusal names the deadline and the URL.

## Goals

- Establish the effective timeout configuration for intel exchanges. *(done: per-call literals, recorded in the plan)*
- If a drip-feed can hold a call open, bound the whole exchange with a deadline independent of the per-socket timeout. *(done: `MAX_EXCHANGE_SECONDS`)*

## Scope

**In:** the timeout and deadline handling in `dfs/core/http.py` and the config defaults that feed it.
**Out:** retry/backoff policy, which already caps attempts and total delay.

## Acceptance criteria

- [x] The effective `timeout_s` default and every caller that overrides it are recorded in this track — the plan's `## Phase 1 record (2026-10-27)` lists all nine call sites plus the signature defaults, and notes that no configuration knob exists.
- [x] A one-byte-per-call connection raises `HttpError` at the deadline rather than running forever — `tests/unit/test_core_http.py::test_http_exchange_deadline_stops_a_drip_feeding_body`, `test_http_exchange_deadline_bounds_the_retry_and_backoff_sequence`, and `test_http_exchange_deadline_stops_a_real_drip_feeding_socket` (a loopback socket sending one byte every 50 ms under a 250 ms timeout, so no read ever times out).
