# What "number one" requires in mobile forensics — a primary-source survey

Researched 2026-10-30. Purpose: settle what the highest-leverage course of action
is for **Dfs / KokertechDFS** — a Python 3.12+ forensics engine, a Rust native
extension (`dfs-core/`), a PySide6 GUI, a Rust TUI, a Click CLI and a PowerShell
module.

Two kinds of claim appear below and they are kept apart. Claims about the outside
world cite the body that owns the statement (NIST, ISO, Cornell LII for the
Federal Rules, the upstream repository's own README). Claims about this
repository were measured on the tree today and say so.

The controlling fact, stated first because everything else follows from it:
**this field does not rank tools by features. It ranks them by published
validation evidence.** A tool with a test report is "tested"; a tool without one
is "unknown", however many parsers it ships.

---

## TL;DR — the levers, in order of leverage per unit of effort

| # | Lever | Why it is the lever (source) | First concrete action in this repo |
|---|---|---|---|
| 1 | A **NIST CFTT Federated Testing** report | NIST runs the same suites itself and publishes vendor results; Federated Testing lets "any lab, agency, individual or vendor" run that same methodology and have the report published. It is the only credential in this field a small team can obtain without a contract. | Run the Federated **Portable Web Server 2.0** suite against `dfs forensics sqlite` and `dfs forensics recover`, publish the report in-repo, submit it to `cftt@nist.gov`. |
| 2 | A **trustworthy artifact** | FRE 902(14) admits copied device data as self-authenticating only when "authenticated by a process of digital identification"; labs will not deploy a binary they cannot trace to a build. | Finish `docs/RELEASING.md`: real tag, `SHA256SUMS`, GitHub build-provenance attestation (SLSA Build L2). |
| 3 | **Installable everywhere examiners work** | ALEAPP's release matrix covers Windows x64/ARM64, macOS arm64/x64 and Linux x64/ARM64 as portable runtime-free downloads with `SHA256SUMS.txt`; androidqf ships a container image and a universal macOS binary. | Add macOS/Linux to the bundle matrix; publish `dfs` to PyPI (the name is unregistered today). |
| 4 | **Parser coverage on the field's own roadmap** | CFTT's published growth list says what the field now considers testable: 2025 adds Google Pay, Apple Pay, Venmo, Cash App, PayPal; Discord, Reddit, Telegram, Signal; KnowledgeC and Biome app-usage logs. | Implement those families with committed fixtures, before adding another surface. |
| 5 | **A licence decision** | The open-source peers this product is compared against are MIT (ALEAPP); GPL-3.0 is what this repo carries today. | Record an ADR: GPL-3.0 or MIT/Apache-2.0, chosen deliberately. |
| 6 | **A standards-conformance table** | ISO/IEC 27037, ISO/IEC 27041, SWGDE 20-F-005 and the ACPO principles are what an examiner's report is checked against. | Map each clause to the artifact this tool emits, or record the gap. |
| 7 | **An evidence-grade corpus + published measurements** | ISO/IEC 27041 exists precisely so a method's suitability can be *assured* rather than asserted; a regression suite is the mechanism. | Publish the suite as assurance evidence: what runs, on what fixtures, with what result. |

Lever 1 is worth more than levers 3–7 combined, and it is nearly free. This
document's recommendation is to spend the next release cycle on 1 and 2, not on
new capability.

---

## 0. First, which "world"

"Number one program in the world" resolves to three different programmes
depending on the audience, and a tool cannot be first in all three:

| World | Currency | Incumbent | What first place means |
|---|---|---|---|
| Professional forensic labs / law enforcement | validated method, court-defensible output, vendor support | Cellebrite, Magnet, MSAB, Oxygen, Belkasoft | A published test report and a method a lab can put in an accreditation file |
| Security research / red team | capability, speed, breadth of app coverage | Frida-based tooling, commercial EDR-bypass suites | Better device access and more app parsers |
| Consent-based civil-society forensics | transparency, open licensing, no infrastructure dependence | MVT / androidqf | Reproducible, auditable, free, and usable by non-specialists |

The repository as it stands — three front-ends over one action registry, a
hash-chained case event chain, an offline case store, 1,846 passing tests — is
built for **row 1**, and row 1 is the only row where "number one" is decided by
something other than money. Recommend competing there. Rows 2 and 3 are
covered as *inputs* (row 3's acquisition formats, row 2's APK/Frida work), not
as the goal.

---

## 1. Evidence: the field's leaderboard is a list of test reports

NIST's CFTT mobile-device page carries the cohort of **DHS-published test
reports for mobile device acquisition tools**, one per tool version:
<https://www.nist.gov/itl/csd/secure-systems-and-applications/computer-forensics-tool-testing-program-cftt/cftt-7>

Read 2026-10-30, the current entries include Cellebrite UFED4PC / Inseyets
(v10.2 and v10.3), Cellebrite Inspector, Magnet Axiom v8.1.0.42087, Magnet
Graykey v4.1.0, Oxygen Forensic Detective v17.1.0.131, MSAB XRY Office / Kiosk
v10.9.0, MOBILedit, Belkasoft Evidence Center X, GMDSOFT MD-NEXT/MD-RED,
DataPilot Desktop and Final Mobile Forensics. Older entries run back to 2012.

That is the leaderboard. Every commercial product this repo would be compared
against appears in it, repeatedly, version after version. **None of the
open-source Android parsers this survey names — ALEAPP, MVT, androidqf — appears
in the list I read.** The absence is the strategic gap: an open tool has never
been validated in public, which is why "open source" still reads as "toy" to a
lab that has to defend its method in court.

The same page publishes the field's own capability roadmap, by year, which is a
ready-made parser backlog:

| Year | What CFTT added to its testable artifact set |
|---|---|
| 2008 | subscriber/equipment identifiers, PIM data, call logs, SMS/MMS, stand-alone files, email, web activity, location, SIM/UICC |
| 2014 | social media: Facebook, Twitter, LinkedIn |
| 2016 | Instagram |
| 2019 | Pinterest, Snapchat, WhatsApp |
| 2022 | TikTok, SQLite database viewer, SQLite command functionality |
| 2024 | timeline analysis, fitness data, Wi-Fi data |
| 2025 | financial data (Google Pay, Apple Pay, Venmo, Cash App, PayPal); social media (Discord, Reddit, Telegram, Signal); application usage logs (KnowledgeC, Biome) |

Two consequences. First, coverage is enumerated by **artifact family**, not by
feature — so a "we have 441 form fields" claim does not move anyone who reads
this list. Second, the 2025 additions are the ones a new tool can lead on,
because they are new enough that no incumbent has a decade of accumulated
advantage in them.

## 2. The credential a small team can actually get

NIST's Federated Testing project is the expansion of CFTT that hands the
methodology out: <https://www.nist.gov/itl/csd/secure-systems-and-applications/computer-forensics-tool-testing-program-cftt/federated>

Stated on that page, in its own words:

- the goal is "to help digital forensics investigators test and, if desired,
  share their results within the digital forensics community";
- the suites "allow any lab, agency, individual or vendor to test their tools
  using the same test methodology CFTT uses";
- the suites "generate that test report for you in a common format";
- results can be emailed to `cftt@nist.gov` to be published, and "sharing
  reports is NOT a requirement for using federated testing".

Three suites exist:

1. **Mobile Device Acquisition Tools Test Suite (Windows OS)** — with a Word
   report template for mobile acquisition and one for cloud data extraction.
2. **Federated Testing Portable Web Server v2.0** — "can be used to test SQLite
   data recovery, forensic string search, and mobile forensics data extraction
   tools". This is the light one.
3. **A live Linux .iso** — disk imaging, forensic media preparation, string
   search, hardware write blocking, mobile extraction; needed only for low-level
   testing.

For this repository the obvious first target is suite 2, because the functional
match already exists: `dfs forensics sqlite` (schema, `sqlite_stat1` counts,
optional deep `PRAGMA integrity_check`) and `dfs forensics recover` (deleted
record carving from free pages and WAL). Both already report truncation and
budget rather than silently returning a short answer — which is exactly the
property an assertion-based test plan rewards, and exactly the property this
repository's own rules make non-negotiable.

Effort is small and bounded: a Windows VM, the suite, the datasets, one report.
Credibility is disproportionate: it would make this the **first open-source
Android forensics engine with a published CFTT-methodology report**, and it can
be repeated every release, which is how the commercial products built their
standing.

Caveat to state in any such report, because NIST states it implicitly by naming
the mechanism "federated": a self-run report is not a NIST-run report. Its value
is proportional to how honestly it records failures — a report listing three
failed assertions is worth more than a clean one nobody believes.

## 3. What the output must carry to be admissible

**FRE 902(14)** (Cornell LII, <https://www.law.cornell.edu/rules/fre/rule_902>)
makes "data copied from an electronic device, storage medium, or file"
self-authenticating "if authenticated by a process of digital identification, as
shown by a certification of a qualified person". Two requirements follow
directly: a **hash-backed identification process** for every copied object, and
a **certification artifact** a qualified person can sign.

**The ACPO four principles** (ACPO Good Practice Guide for Digital Evidence v5;
widely mirrored, e.g.
<https://www.digital-detective.net/digital-forensics-documents/ACPO_Good_Practice_Guide_for_Digital_Evidence_v5.pdf>)
are the UK counterpart, and principle 1 — no action taken should change data that
may later be relied upon — is the one a *tool* can be judged on directly.

**ISO/IEC 27037:2012** (<https://www.iso.org/standard/44381.html>) covers
identification, collection, acquisition and preservation of digital evidence: the
procedural frame the case store lives in.

**ISO/IEC 27041:2015** (<https://www.iso.org/obp/ui/fr/#iso:std:iso-iec:27041:ed-1:v1:en>) is the one
almost nobody in this product category documents against: guidance on assuring
the suitability and adequacy of an investigative *method*. A tool that publishes
its test suite, its fixtures and its failure semantics has answered 27041; a tool
that publishes a feature list has not.

**SWGDE** owns the analysis-side best practices and its mobile documents are on
the AAFS/OSAC standards path:
*Best Practices for Mobile Device Forensic Analysis* 20-F-005 v2.0 (2026-06-23,
<https://www.swgde.org/documents/published-complete-listing/20-f-005-swgde-best-practices-for-mobile-device-forensic-analysis/>)
and *Best Practices for Mobile Device Evidence Collection, Preservation,
Handling and Acquisition* 18-F-003 v2.0 (2025-02-28).
The OSAC Registry (<https://www.nist.gov/osac/registry>) is where a lab looks to
see which of these a vendor claims to follow.

None of this is a reason to bolt on compliance theatre. Each item above maps to
something this repository *already does* and does not say:

| Requirement | What already exists here | What is missing |
|---|---|---|
| Hash every copied object | case artifact registration and verification (`dfs/core/_case_artifacts.py`, `dfs/core/custody.py`), chain-of-custody records | a single exported "certification pack" |
| Do not change the evidence | evidence databases are opened read-only through a private copy (`open_evidence_db`, `dfs/core/sqlite_io.py`), so neither bytes nor directory change | the doc states it; the *report* does not |
| Record everything done | hash-chained case event chain | an examiner-readable transcript |
| Assure the method | 1,846-test suite, `--check` guards on generated files, 289 test files | a written assurance statement and a published validation run |

## 4. Evidence: distribution is part of being "the best"

The open-source peers publish for the platforms examiners actually own, and they
make the download checkable:

- **ALEAPP** (<https://github.com/abrignoni/ALEAPP>, MIT): portable
  `*-windows-x64-portable.zip`, `*-windows-arm64-portable.zip`, macOS `.dmg` for
  Apple Silicon and Intel, Linux x64/ARM64 `.AppImage`; "pre-built releases need
  no Python installation"; "SHA256SUMS.txt in each release lets you check a
  download".
- **androidqf** (<https://github.com/mvt-project/androidqf>): GoReleaser builds
  for Linux/Windows/macOS including a universal macOS binary, a container image
  on `ghcr.io`, an `unbundle` build tag for distro packagers, and an acquisition
  archive carrying `hashes.csv` plus per-module `status` (`completed`, `partial`,
  `failed`) in `acquisition.json`.
- **MVT** (<https://github.com/mvt-project/mvt>): `pip install mvt` and
  `uv tool install mvt`, shell completion for bash/zsh/fish, and a documented
  plugin-package mechanism that extends the CLI and the check commands.

Measured against that, today:

| Fact | Value (2026-10-30) |
|---|---|
| Licence | **GPL-3.0** (`LICENSE`) |
| Frozen bundle | onedir via `packaging/kokertechdfs.spec`; CI builds and starts it |
| Wheel | built in CI and installed into a throwaway venv by the `packaging` job |
| `SHA256SUMS` | produced by the `release` job (`docs/RELEASING.md`) |
| PyPI project `dfs` | **not registered** (`https://pypi.org/pypi/dfs/json` → 404) |
| PyPI project `kokertechdfs` | **not registered** (same check, 404) |
| Code signing | none — `docs/RELEASING.md` says so in its own "what the gates do not cover" |
| Remote | none configured, so no tag has ever produced a release |

So the release machinery is written and has **never run end to end**. That is
lever 2, and it is a switch rather than a project.

For supply-chain trust the primary reference is SLSA, whose Build track is
explicit: L1 "provenance exists", L2 "signed provenance, generated by a hosted
build platform", L3 "hardened build platform"
(<https://slsa.dev/spec/v1.1/levels>). GitHub Actions plus an attestation step
is L2. PyPI's Trusted Publishing is the matching upload path — OIDC tokens
exchanged for a 15-minute API token, so no long-lived release credential exists
to steal (<https://docs.pypi.org/trusted-publishers/>).

## 5. Where this repository already leads

Measured today, not remembered:

- 385 Python files, 101,552 lines; 182 Rust files, 406,123 lines.
- 22 module packages under `dfs/modules/`.
- 101 catalogued actions (`docs/MODULES_REFERENCE.md`) rendered from one
  registry into GUI, TUI and CLI, with 441 generated form fields
  (`dfs_headless_cli/action_field_specs.py`).
- 200 unit test files and 42 GUI test files; last full run 1,846 passed,
  11 skipped, 414 deselected by the `gui` marker.
- A hash-chained case event chain, a custody module, and evidence databases
  that are never opened read-write.

Very few open-source forensics projects have a GUI, a TUI and a scriptable CLI
generated from one action table, and fewer still pair a Python API surface with a
Rust core whose `#[pyfunction]` set is contract-checked (52/52 per `AGENTS.md`).
That is the durable asset. The honest counterweight is the repo's own audit:
`conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md` rates the release gate
**ship with conditions**, and three of the seven tracks still open are the ones
whose proof needs a tag or a CI runner — i.e. the same gap lever 2 names.

## 6. What not to chase

**Do not compete on device access for current, encrypted Android.** That race is
hardware, zero-days and litigation, it is won by appliance vendors, and the
open-source side already concedes the ground: androidqf's own README states that
`adb backup -all` "doesn't extract anything for almost all apps" since Android
12+. A tool that promises extraction it cannot deliver produces exactly the
failure this product's central correctness rule forbids.

**Do not chase feature-count parity** with a suite that has 400 parsers. CFTT
enumerates coverage by artifact family with dates; a reader of that page can see
in one glance that yesterday's families are table stakes and today's are open
ground.

**Do not ship "AI-powered" claims without a measurement.** The repository has
an `dfs/modules/ai/` package; its value in this field is ranking and anomaly
triage an examiner can explain in testimony, not model names.

## 7. The course of action

### 0–30 days — become a tool with evidence

1. Add a remote, tag `v1.4.0`, let `.github/workflows/ci.yml` produce the wheel,
   the sdist, the bundle and `SHA256SUMS`, and attach them. Everything for this
   is already written in `docs/RELEASING.md`; it has never executed.
2. Publish the wheel with **Trusted Publishing** and attach a provenance
   attestation (SLSA Build L2). Verifying a download then proves *who built it*,
   which today's `SHA256SUMS` does not.
3. Run **CFTT Federated Testing suite 2** against `dfs forensics sqlite` and
   `dfs forensics recover`; commit the report under `conductor/audits/` (it is a
   point-in-time record, which is what that directory is for) and email it to
   `cftt@nist.gov`.
4. Turn the ACPO/ISO/FRE mapping in §3 into a page the tool emits, not a page in
   the docs: hash list, tool version, examiner, UTC acquisition window, the case
   chain digest — one signable certification artifact.

### 30–90 days — become a tool with coverage

5. Implement the 2025 CFTT families: Google Pay, Apple Pay, Venmo, Cash App,
   PayPal; Discord, Reddit, Telegram, Signal; KnowledgeC and Biome. One family,
   one fixture, one test, one `--check` drift guard, in that order.
6. Extend the release matrix to macOS and Linux (portable archives plus an
   AppImage), matching the shape examiners already expect from ALEAPP.
7. Publish an assurance statement: which suites run in CI, on what fixtures, with
   what they do not cover — the ISO/IEC 27041 answer.

### 90–365 days — become the tool others extend

8. Document the existing plugin loader (`dfs/core/plugin_loader.py`) to the
   standard ALEAPP sets — declared input paths, output types, sample data — so a
   third party can add an artifact family without touching the core.
9. Record the licence decision as an ADR. GPL-3.0 is defensible for a tool meant
   to stay open; it is also the single hardest blocker for a lab or vendor that
   would embed the engine, and every peer named above chose MIT or a bespoke
   licence. Either answer is fine; not deciding is not.
10. Seek independent validation: hand the Federated report and the suite to a
    university or lab, and publish their critique alongside it. A tool that
    publishes its own worst findings is the one an examiner trusts.

## 8. What would falsify this plan

- **If the goal is revenue, not adoption**, the ordering changes: extraction
  capability and support contracts outrank validation reports, and the licence
  question becomes decisive rather than optional.
- **If CFTT's mobile acquisition suite cannot drive a headless CLI** (it is
  documented as a Windows suite with Word report templates, and the tool under
  test is normally an application with a UI), then suite 2 — SQLite recovery and
  string search — is the only realistic first target, and the mobile families
  have to be validated some other way. **Unverified**: the suite itself was not
  downloaded for this survey.
- **If the appliance vendors publish open parsers** — Cellebrite and Magnet
  already publish artifact references and some open tooling — the coverage moat
  in §7.5 narrows; the defensibility moat in §7.1–7.4 does not.

## Method & limitations

- Read in full or in the part cited: the NIST CFTT Mobile Devices page, the NIST
  Federated Testing page, `law.cornell.edu` Rule 902, `slsa.dev` spec v1.1
  security levels, `docs.pypi.org` Trusted Publishing, the ALEAPP, androidqf and
  MVT READMEs on GitHub, and this repository's `LICENSE`, `docs/RELEASING.md`,
  `conductor/audits/README.md`, `conductor/tracks.md` and
  `conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md`.
- **PDFs could not be read by the fetch tool**, so the contents of the DHS test
  reports, the NIST Mobile Device Forensic Tool Test Specification v3.3, the
  ACPO guide v5 and the SWGDE documents are represented here only by what their
  HTML landing pages state. Every assertion-level claim about those documents is
  therefore absent rather than assumed.
- Repository metrics (line counts, file counts, action and field counts) were
  measured today with `find`/`wc`/`grep`; the test total is the last full run
  recorded in the session log, not a re-run during this survey.
- PyPI and GitHub facts are a snapshot of 2026-10-30. A name unregistered today
  can be taken tomorrow.
- `iso.org` answers 403 to both the fetch tool and `curl`, so the two ISO links
  are the catalogue entries returned by search, not pages opened here. The
  standard numbers and titles are from those entries; no clause of either
  standard was read.
- The licence comparison is about *adoption friction as documented by each
  project's own licence file*, not legal advice; whether GPL-3.0 blocks a given
  lab depends on how it embeds the engine, which this survey did not model.
