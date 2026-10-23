# Implementation Plan: Text-mined network evidence must not invent hosts

Work on the DNS text miner, `dfs/modules/network/_pcap_dns.py` (72 lines), reported as F-4 and F-6
in `SCAN_REPORT_Dfs_20261021.md`. Two phases: honesty about where an answer came from, then honesty
about how much was read.

## Phase 1: Attribute answers where they were seen

- [x] Task: Write failing tests in `tests/unit/test_network_parser.py` for (a) two `qname=` queries
      and one `answer=`, (b) a filename such as `config.json`, (c) a hint match that the `_DOMAIN`
      sweep currently re-emits.
- [x] Task: Replace the text-global `answers[0]` fallback (`_pcap_dns.py:21`) with attribution from
      the same line or hint unit, and state the adjacency rule in the `extract_dns_records`
      docstring.
- [x] Task: Narrow `_DOMAIN` (`_pcap_dns.py:8`) so a bare file extension does not qualify; keep
      `example.test`, `www.example.com` and the existing `http` guard working, and deduplicate hint
      and domain matches so each `(query, answer)` pair is emitted once.
- [x] Task: Confirm `dfs/modules/network/parser.py:207` merges text records into decoded ones
      without reintroducing a text-global answer, and run the three parser test files green.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Attribute answers where they were seen'
      (Protocol in workflow.md)

## Phase 2: The cap is reported

- [x] Task: Replace `return out[:150]` (`_pcap_dns.py:36`) with a return that carries truncation —
      a `(records, truncated_count)` pair or a small result type matching `SecretScanResult` — and
      update `extract_dns_queries` and `summarize_dns_queries` for the new signature.
- [x] Task: Emit `truncated` and `dropped_count` from `summarize_dns_records`, and make it clear
      whether `query_count` is the pre-cap count or the capped one; no surface may present the cap
      as the total.
- [x] Task: Add an end-to-end test through `dfs/modules/network/parser.py` with 200 distinct
      queries, and record both phases under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: The cap is reported'
      (Protocol in workflow.md)

## Verification record (2026-10-21)

Implementation: `dfs/modules/network/_pcap_dns.py` — per-line answer attribution, a
`_PUBLIC_SUFFIXES` shape check for the unanchored sweep (hint matches stay unfiltered, because
there the text itself says the token is a hostname), one emission per query, and
`DnsExtraction`/`extract_dns_records_with_status` carrying `truncated`/`dropped_count`.
`dfs/modules/network/parser.py` merges `text_dns.records` and passes the cap into
`summarize_dns_records`, whose `query_count` is now the observed total and whose `returned_count`
is what the list holds.

Checks run on 2026-10-21, all green:

- `pytest tests/unit/test_dns_text_mining.py tests/unit/test_network_parser.py
  tests/unit/test_network_parser_phase4.py tests/unit/test_network_parser_status.py -q` → 21 passed.
- `pytest tests/unit tests/modules -m "not integration" -q` → exit 0.
- `ruff check .`, `ruff format --check .`, `ty check` → clean (one SIM905 and one formatting drift
  found and fixed, then re-run).

Before/after, executed on 2026-10-21 against `HEAD`'s `_pcap_dns.py` and the new one:

| Input | Previous | Now |
|---|---|---|
| two `qname=`, one `answer=10.0.0.1` on a third line | both queries answered `10.0.0.1`, each re-emitted unanswered | both unanswered, each emitted once |
| `config.json main.py libfoo.so` | three "domains" | none |
| 200 distinct queries | 150 records, `query_count: 150` | 150 records, `truncated: true`, `dropped_count: 50`, `query_count: 200` |

The lossy `extract_dns_records` keeps its signature, so the earlier probe in the scan report still
runs; its results now differ in exactly the three ways above.

Manual verification still required: analyse a capture whose payload contains a busy DNS log and
confirm the report reads `query_count` as the total with a truncation notice, rather than the cap.

## Verification record

Fill this in as phases close, citing the command and its outcome. At minimum:

- the executed probe in the spec's Overview must now produce no answered pair;
- 200 distinct queries must report `truncated` with `dropped_count: 50`;
- `pytest tests/unit/test_network_parser.py tests/unit/test_network_parser_phase4.py
  tests/unit/test_network_parser_status.py` exits 0;
- any updated expectation from the old behaviour is named here with its reason.

## Closure record (2026-10-24) — archived

Re-checked against the tree with the spec's own probe, run on 2026-10-24:

| Input | Result |
|---|---|
| `qname=a.example`, `qname=b.example`, `answer=10.0.0.1` | both queries, `answer: None`, emitted once each |
| `config.json main.py libfoo.so AndroidManifest.xml` | `[]` |
| `example.test www.example.com` | both emitted |
| 200 distinct `qname=` lines | `truncated=True`, `dropped_count=50`, 150 records |
| `summarize_dns_records` on the above | `query_count=200`, `returned_count=150`, `truncated=True`, `dropped_count=50` |

The adjacency rule — "an answer is attributed only to a query on the **same line**" — is stated in
the module docstring and in `extract_dns_records_with_status`. The cited parser files are green.

The manual checkpoint stays open: the run above feeds the miner text directly rather than a capture
file, so no busy capture has been read end to end by a human. Recorded as an open limitation in
`conductor/tracks.md`.
