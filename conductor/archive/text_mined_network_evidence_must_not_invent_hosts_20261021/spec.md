# Feature Specification: Text-mined network evidence must not invent hosts

## Overview

`extract_dns_records` mines DNS-shaped text out of captures and plain-text logs, and it makes
three claims the text does not support:

1. `dfs/modules/network/_pcap_dns.py:21` assigns the first answer found **anywhere** in a text to
   **every** query in that text (`answer = answers[0] if answers else None`).
2. `_DOMAIN` (`dfs/modules/network/_pcap_dns.py:8`) matches any `word.ext`, so `config.json`,
   `main.py` and `libfoo.so` are emitted as hostnames an app contacted.
3. `dfs/modules/network/_pcap_dns.py:36` returns `out[:150]`, and no caller knows about the cap.

Executed at HEAD (2026-10-21): two `qname=` queries with one `answer=` both received `10.0.0.1`; each
host was then re-emitted unanswered by the `_DOMAIN` sweep, so the query count double-counts the
hosts that were found; 200 distinct queries produced 150 records with no flag.

The records reach the report through `dfs/modules/network/parser.py:207`, and
`summarize_dns_records` then counts the capped list — so a busy capture reports `query_count: 150`
and reads as complete.

## Goals

- An answer appears on a query only when the source text attached that answer to that query.
- A filename or library name is never a hostname.
- A capped result says it was capped, and says how many records were dropped.

## Scope

**In:** `extract_dns_records`, `extract_dns_queries`, `summarize_dns_records`,
`summarize_dns_queries`, and the parser call site that consumes them
(`dfs/modules/network/parser.py:207`).

**Out:** the packet decoder in `dfs-core/src/pcap.rs` (it decodes real DNS and is not affected);
replacing text mining with a payload parser; changing how text-mined records are merged with
decoded ones beyond the existing `seen_dns` set.

## Acceptance Criteria

- [ ] A text containing `qname=a.example`, `qname=b.example` and one `answer=10.0.0.1` yields no
      record whose `answer` is `10.0.0.1`.
- [ ] An answer is attributed only when it appears in the same unit as its query (same line, or a
      documented adjacency rule), and that rule is stated in the `extract_dns_records` docstring.
- [ ] `config.json`, `main.py`, `libfoo.so` and `AndroidManifest.xml` are not emitted as queries,
      while `example.test` and `www.example.com` still are.
- [ ] Each `(query, answer)` pair is emitted at most once, so a query found by the hint regex is not
      re-emitted by the domain sweep.
- [ ] A text with 200 distinct queries reports a truncation flag and the exact number of dropped
      records, and `summarize_dns_records` exposes the same flag.
- [ ] Existing text-mining tests pass; any expectation that encoded the old behaviour is updated
      with the reason recorded in the plan's verification record.

## Verification

```bash
pytest tests/unit/test_network_parser.py tests/unit/test_network_parser_phase4.py \
       tests/unit/test_network_parser_status.py
.venv/Scripts/python.exe -c "from dfs.modules.network._pcap_dns import extract_dns_records; \
print(extract_dns_records(['qname=a.example\nqname=b.example\nanswer=10.0.0.1']))"
```
