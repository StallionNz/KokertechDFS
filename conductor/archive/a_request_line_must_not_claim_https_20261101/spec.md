# Feature Specification: A request line must not claim https

## Overview

`_request_url` prefixed every parsed request line with `https://`. A line read
out of a capture — `GET /login HTTP/1.1` plus `Host:` — is cleartext by
definition, so the stored `url`, `pattern` and `fingerprint` all claimed TLS the
capture never showed. Because every synthesised URL began with `https`, the
"Cleartext HTTP requests were observed" review note could never fire.

Found as `ENHANCE-9` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Keep the scheme unknown for a bare request line, and say that it was inferred.
- Drive the cleartext review note off that flag.

## Scope

**In:** `_request_url` and the request records in
`dfs/modules/network/_pcap_http.py`; the cleartext note in
`dfs/modules/network/api_discovery.py`.

**Out:** the response parser, the fingerprint format, and the grouping.

## Acceptance criteria

- [x] `GET /login` + `Host: evil.example` yields `url == "evil.example/login"`,
      `scheme is None`, `scheme_inferred is True`.
- [x] A request line carrying an absolute URL keeps its stated scheme and is not
      marked inferred.
- [x] The review note appears for an inferred scheme and not for an https-only
      capture.
