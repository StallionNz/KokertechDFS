# Feature Specification: Cap the response body the threat-intel client reads

## Overview

Both request paths in `dfs/core/http.py` open an `HTTPSConnection` with a per-operation timeout and then call `data = resp.read()` (`dfs/core/http.py:320` and `dfs/core/http.py:430`). The timeout bounds each socket operation, not the total bytes, and there is no `Content-Length` check before the read. An endpoint that answers with a multi-gigabyte body — a TAXII server, or an on-path server when the user configures a host — makes the process allocate until the OS kills it, which loses the run and, in the frozen build, kills the process with no verdict recorded.

## Goals

- Bound the bytes any single response can make the process hold.
- Fail loudly, naming the ceiling, instead of dying from memory pressure.

## Scope

**In:** the two response reads in `dfs/core/http.py` and their callers' error handling.
**Out:** a total-exchange deadline, which is filed separately as NV-2 because its deployed timeout value is not in the repository.

## Acceptance criteria

- [ ] `pytest tests/unit/test_core_http.py -k body_cap` — a fake connection whose `read(amt)` returns one byte forever must raise `HttpError` after the cap instead of hanging or growing.
- [ ] A response under the cap is returned unchanged, so normal threat-intel payloads still parse.
