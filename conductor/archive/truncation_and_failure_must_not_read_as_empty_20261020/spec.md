# Truncation and failure must not read as empty

## Overview

Two analysis paths publish a result shape that cannot express "I stopped early"
or "I could not read this". The APK secret scanner breaks out of its archive
loop at a fixed entry cap without recording that it did
(`dfs/modules/apk/secrets.py:214`) and then derives its status from the match
count (`:242`), so a bounded scan with no hits is indistinguishable from a
complete scan with no hits. The network parser returns a capture dictionary with
no status field at all (`dfs/modules/network/parser.py:160`), so a file that is
not a capture renders as a capture with zero packets. Both violate the product's
central correctness property: a failed or partial acquisition must never render
as evidence that is absent (`conductor/product.md`).

## Problem and evidence

- **F-5 — a truncated secret scan reports "nothing found".**
  `scan_archive_with_status` increments a candidate counter and breaks at
  `if count > max_files` (`dfs/modules/apk/secrets.py:214`; the default is 500 at
  `:192`) with no `AcquisitionLog` record, then publishes
  `status=acquisitions.status(found=bool(matches))` (`:242`), which is `empty`
  when nothing matched. Proved by execution (report §10.2): an APK with 500
  innocuous entries and a 501st entry containing an AWS key scanned as
  `empty 0 0` — status, matches, acquisition errors.
  `max_files` appears in no test.
- **F-6 — an unparseable capture is returned as a capture.** `analyze_pcap`
  returns `{"total_packets": None, "protocols": {}, ...}`
  (`dfs/modules/network/parser.py:160`) with no status key. Both failure routes
  are logging-only: the native parse failure at `:49` and the scapy fallback at
  `:103` emit tracebacks and fall through to the same dict. Proved by execution
  (report §10.3): the returned keys are `connections, dns, hosts, http, pcap,
  protocols, texts, tls, top_ports, total_packets` — no `status`, no `error`.

## Requirements

- **R1** (F-5) Hitting the entry cap must be recorded through the
  `AcquisitionLog` already in scope, so the result cannot report `empty` when the
  scan stopped early.
- **R2** (F-5) The cap must stay a cap: no change may make the scanner walk an
  unbounded number of entries, and the record must be written without reading
  past the boundary.
- **R3** (F-5) The status precedence is explicit and tested: a truncated scan with
  matches is `partial` (or the closest existing value), a truncated scan without
  matches is not `empty`, and a complete scan without matches stays `empty`.
- **R4** (F-6) `analyze_pcap` must express the outcome: a parse failure returns a
  status/error pair alongside the existing payload keys, and a genuinely empty
  capture remains distinguishable from a failed parse.
- **R5** (F-5, F-6) Both behaviours are pinned by tests that fail first: one
  builds an archive whose only secret sits past the cap, the other feeds
  `b"not a capture"` to the parser.

## Acceptance criteria

- APK cap (report §10.2):

  ```python
  # 500 x assets/fN.txt = "hello world", then assets/zzz_last.txt =
  # "key=AKIAIOSFODNN7EXAMPLE"
  from dfs.modules.apk.secrets import scan_archive_with_status

  r = scan_archive_with_status(apk)
  print(r.status.value, len(r.matches), len(r.acquisition_errors))
  ```

  Expected after this track: a status that is **not** `empty`, with the
  truncation visible in `acquisition_errors` (or an equivalent recorded field).
  Observed before: `empty 0 0`.
- Control case: the same 500 entries with no secret at all still reports `empty`
  and no acquisition errors — the fix must not turn every scan into a warning.
- With the secret inside the first 500 entries, the scan reports the match and a
  non-empty status, unchanged from today.
- Network capture (report §10.3): `sorted(analyze_pcap(p))` for
  `p = b"not a capture"` includes a status key whose value marks the parse as
  failed, and a well-formed capture still reports `ok`/`empty` consistently.
- `pytest tests/unit -q` green; whole suite green before the track closes.

## Non-functional bounds

- The APK scan must remain bounded: the cap stays, and the fix adds one record,
  not another pass over the archive.
- The pcap parser keeps its existing 256 MB / 250,000-packet ceilings
  (`dfs-core/src/pcap.rs:10`); this track changes the reported outcome, not the
  limits.
- No new dependency, and no change to the native parser's signature.

## Out of scope

- Streaming the capture instead of reading it whole (a separate performance
  finding; not measured, and not needed for the outcome).
- Raising or removing either ceiling.
- The exploit modules' success reporting (F-7 to F-9, a separate track).
- Any change to `AcquisitionStatus` semantics beyond the values already defined.
