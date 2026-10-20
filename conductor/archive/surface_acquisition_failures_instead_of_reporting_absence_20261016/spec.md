# Specification: Surface acquisition failures instead of reporting absence

**Track type:** `refactor` · **Rank 5** · **Findings:** F-4 (scan report §6, ranked §8.4 #5)
**Note:** highest-impact substantive change in the scan (impact 5). Report §8.4 says
to start it alongside ranks 1–2 rather than after them.

## Overview

Six acquisition paths collapse *the acquisition failed* into *there is nothing
there*. Each of them swallows the exception and returns the same value it would
return for a device that genuinely has no such artefact:

| Site | What is lost |
|---|---|
| `dfs/modules/credentials/pin.py:100` | the `locksettings.db` pull and `SELECT`; any failure falls through to default detection |
| `dfs/modules/credentials/pin.py:131` | the `su` probe deciding whether `password.key`, `gesture.key`, `gatekeeper.*`, `spblob` exist — falls through to `has_legacy_pwd = False`, `has_gatekeeper_key = False`, `spblob_count = 0` |
| `dfs/modules/crypto_wallet/wallet.py:315` | keystore scan; parse failure returns an empty match list |
| `dfs/modules/crypto_wallet/wallet.py:368` | failed decode yields `text = ""`, indistinguishable from an empty file |
| `dfs/modules/apk/secrets.py:190` | a failed secret scan reports *no findings* |
| `dfs/modules/credentials/_passkey_exports.py:196`, `:201` | export failures swallowed, one of them inside a `finally` |

For a tool whose output is evidence, this is a correctness defect, not a style
finding: the report cannot distinguish "this device has no lock screen" from "we
could not read this device". The tool asserts what it did not read.

Report §8.1 merge note: these are **one finding with six citations**, not six
findings. They share one root cause — a two-valued result that cannot express
"failed" — and one remedy. The correct unit of work is the result type.

## Goals

1. Make "not examined" representable.
2. Carry it into the case report, so a partial acquisition renders as partial.
3. Leave the genuinely best-effort paths alone.

## Requirements

- **R1** (F-4): acquisition paths get a third outcome — `ok` / `empty` / `failed`
  — rather than a bare `dict` or list whose emptiness is overloaded.
- **R2** (F-4): every one of the six sites distinguishes failure from absence. At
  minimum it logs at `warning` with the exception; properly, it records the failure
  in an `acquisition_errors` collection on the result.
- **R3** (F-4): the reporter can print a partial state — e.g. "partial: 2 sources
  unreadable" — instead of a clean bill of health.
- **R4** (F-4): the deliberately best-effort sites stay as they are:
  `dfs/core/http.py:219`, `dfs_headless_cli/main.py:107`,
  `kokertechdfs/ui/module_window.py:516` (the last is labelled
  `pass  # best-effort; never block the UI`). They are justified and labelled;
  a blanket rewrite would obscure the six real defects.
- **R5**: the advisory from the security persona — the same swallow shape recurs in
  the wireless and USB capture paths — is in scope for the *mechanism*, not for
  unbounded scope creep. If those paths share the result type, they are converted;
  if not, they are enumerated as a follow-up.
- **R6**: `dfs-core/src/pcap.rs` remains the only Rust module without a test
  (see the honest correction in report §4.3) — untouched by this track.

## Non-Functional Requirements

- No behaviour change for a successful acquisition: same output, same shape of
  data for a fully-read device.
- The new state must not be representable as a silent default — a caller that
  ignores it must not accidentally treat `failed` as `empty`.

## Dependencies

- None strictly, but it is cleanest after rank 1 (so the suite is green and a
  regression is visible) and it is the natural companion to rank 4 (both touch
  the acquisition path's honesty about what happened).

## Acceptance Criteria

- [ ] `grep -rn -A1 "except Exception" dfs/modules/credentials/pin.py dfs/modules/crypto_wallet/wallet.py dfs/modules/apk/secrets.py | grep pass` → **no unlabelled hits**.
- [ ] A test per site proving a simulated acquisition failure produces a non-`ok` status rather than an empty result.
- [ ] A test proving the report/result rendering shows a partial state when a source failed.
- [ ] The three justified best-effort sites still swallow by design (asserted, so the change is provably scoped).
- [ ] Full suite green.
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
