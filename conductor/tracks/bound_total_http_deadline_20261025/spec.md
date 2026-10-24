# Feature Specification: Put a total deadline on threat-intel exchanges

## Overview

`dfs/core/http.py:316` constructs `http.client.HTTPSConnection(host, timeout=timeout_s, context=ctx)`, which applies `timeout_s` to connect and to each read. A server that sends one byte just under the timeout holds the exchange open without ever tripping it. **The impact is not yet proven:** the missing facts are the configured `timeout_s` default and whether any caller lowers it; both live in configuration defaults this pass did not read. Until they are known, this track is `needs_validation` and carries no severity.

## Goals

- Establish the effective timeout configuration for intel exchanges.
- If a drip-feed can hold a call open, bound the whole exchange with a deadline independent of the per-socket timeout.

## Scope

**In:** the timeout and deadline handling in `dfs/core/http.py` and the config defaults that feed it.
**Out:** retry/backoff policy, which already caps attempts and total delay.

## Acceptance criteria

- [ ] The effective `timeout_s` default and every caller that overrides it are recorded in this track.
- [ ] A fake connection returning one byte per call with sub-timeout sleeps raises `HttpError` at the deadline rather than running forever.
