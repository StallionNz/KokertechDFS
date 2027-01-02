# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Entries are moved from `## [Unreleased]` under a version heading when a track
completes (see `conductor/workflow.md`).

## [Unreleased]

## [1.4.2] - 2027-01-03

### Fixed

- **CI and native fuzzing green.** Fixed the PowerShell fallback test shim
  and regenerated the repository graph map so the full CI matrix passes.
  The fuzz workflow now installs cargo-fuzz correctly, uses the nightly
  toolchain on the gnu target, and sets `ASAN_OPTIONS=detect_leaks=0` so
  libpython exit leaks do not fail corpus replay; all five fuzz targets
  pass a full 300-second run with no crash findings.
- **Repository URLs corrected.** Homepage, repository and clone URLs now
  point at `StallionNz/KokertechDFS`, and the stale `dfs.vercel.app`
  documentation URLs were removed from packaging metadata.

### Changed

- **PyPI publishing is opt-in.** The publish job only runs on a release tag
  when the `PUBLISH_PYPI` repository variable is set to `true`; cutting a
  GitHub release no longer attempts a PyPI upload by default.

### Fixed

- **CI gates green again.** `ty check` failed on the traffic-analysis payload
  builder (dict-or-empty narrowing), the packaging job lacked the Qt runtime
  libraries root `conftest.py` needs at collection, and `cargo deny` reported
  new advisories in the locked Rust tree. Dependencies updated
  (`cargo update`, `pyo3` 0.29, `rusqlite` 0.41 / libsqlite3-sys 0.39.1);
  `deny.toml` now ignores only chrono-unmaintained, a transitive
  build-dependency via yara-x-proto with no direct use here. Round two:
  `pip-audit` advisories cleared by updating the locked Python tree
  (aiohttp, certifi, filelock, msgpack, pillow 13.0.0, pypdf, setuptools,
  svglib, urllib3) except CVE-2026-137940, for which no fixed Pillow
  release exists yet and which needs `ImageMath`, unused here — ignored in
  CI with a review date; the generated repo graph map was regenerated.

### Added

- **A generated graph map of the repository.** `docs/REPO_GRAPH_MAP.md` answers
  what a file listing cannot: which area imports which (a layer-grouped Mermaid
  diagram), every area-to-area edge with its importing-file count, the twenty
  modules with the widest fan-in, the import cycles that exist today (none, as
  of this entry), the entry points, and the Rust crates with their declared Cargo
  path dependencies — `dfs-core` depends on `dfs-tui`, not the reverse. It is
  produced by `scripts/gen_repo_graph_map.py`, which walks the tree and parses
  whole import statements with `ast` rather than matching text, so an import
  inside a function or a `TYPE_CHECKING` block is counted. `--check` exits
  non-zero when the document is stale, like the other generators.
- **A gate for the track registry's counts.** `conductor/tracks.md` states, per
  set, how many tracks are not started, awaiting manual verification,
  implemented or archived, and those numbers were maintained by hand: on
  2026-11-05 the 2026-10-31 set read "7 open of 8" while five of its seven
  plans had landed, and the advisory set was listed as open work with every box
  ticked. `scripts/check_track_registry.py` recomputes each heading's counts
  from the plans' checkboxes and fails on a heading that disagrees, on a heading
  carrying no counts to check, on a `conductor/tracks/` directory with no row
  and on a row with no directory. `open of N` no longer absorbs a plan whose
  only unticked box is a manual checkpoint — the count that read as correct
  while five of seven had landed — and the archived count is attributed through
  the `## Archived Tracks` section that names the set, so an untagged archive
  entry fails rather than being trusted. It runs in CI beside the document and
  generated-artifact guards, and `scripts/agent_doctor.py` reports it at session
  start.

### Fixed

- **Closing the manifest viewer cancels its integrity hashing.** `stop()` set a
  flag and joined for two seconds, but nothing told the worker to stop, so a
  closed dialog kept re-hashing a multi-gigabyte case on a daemon thread. The
  dialog now passes a cancellation event into `case_integrity_report`, which
  checks it between artifacts and raises `ExportCancelled`.
- **The TUI restores the terminal on failed startup and on panic.** Raw mode
  and the alternate screen were entered before signal-handler registration, and
  only the normal path restored them, so a registration error returned or a
  panic in the event loop left the console raw with the explanation hidden.
  A drop guard now restores the terminal on every early return and unwind.
- **frida-server archives are size-capped and verified before they are
  cached.** `lzma.decompress` allocated from the archive's own header before
  the pinned digest was compared, so a poisoned or corrupted download could
  exhaust memory first, and a mismatched binary stayed in the 30-day cache. The
  expansion is now bounded to 256 MiB, the bytes are hashed before anything is
  written, and a cached binary that fails its digest is deleted so the next
  call re-downloads.
- **Media extraction reads only the EXIF header of a JPEG.** The media loop
  called `read_bytes()` on every pulled `.jpg` to parse metadata that ends at
  the start-of-scan marker, so peak memory tracked the largest single image
  and could fail with `MemoryError` after the expensive pull. The parser now
  receives a 256 KiB prefix, which covers every 64 KiB EXIF segment.
- **A case bundle no longer follows a symlink out of the case.** The `logs/`
  and `reports/` walk wrote every entry for which `is_file()` was true, which
  includes a symlink, so a link planted in `logs/` shipped the target's bytes
  under a case-internal name while registered artifacts were already refused
  for the same condition. Links are now skipped and named in `skipped_links`
  in `export_metadata.json`.
- **Runtime memory search and heap dumps close their Frida session.** Both
  helpers spawned the app, loaded a script and returned without unloading the
  script or detaching, so a timed-out `Memory.scanSync` kept running on the
  device and every call leaked a session. They now unload and detach in a
  `finally`, including when the script fails to load.
- **Browser extraction no longer reports an unreadable database as an empty
  one.** Chrome downloads, cookies and saved logins, and all three Firefox
  extractors returned `[]` when every candidate path failed to pull or parse,
  so a locked or unreadable database was indistinguishable from a browser with
  nothing in it and was written to the case as a zero-row artifact. They now
  raise `DeviceError`, matching Chrome history and bookmarks; `[]` still means
  a database was read and its table was empty.
- **A report names the analyses it could not read.** The traffic and APK tabs
  turned a missing, oversized (over the 4 MiB parse cap) or malformed analysis
  JSON into the same empty state as a case with nothing registered, so a report
  could print "No APK analyses are registered" while a registered analysis was
  sitting in the case with a matching hash. Both loaders now return either the
  parsed object or the artifact and the reason it was skipped; `traffic_skipped`
  and `apk_skipped` carry those rows into the report, `skipped_count` goes into
  each summary, and the tabs list every skipped path with its reason instead of
  the empty-state sentence.
- **A timeline event no longer wears the acquisition time.** `forensics timeline`
  dated an untimed media, location, Wi-Fi or Bluetooth record from the mtime of
  the JSON copy it read, so a record with no time of its own sorted as the newest
  observation in the case — and was counted in `undated_items` as well, once as a
  dated event and once as undated. That fallback is gone: such a record now
  appears only under undated items, with their count and truncation fields. Each
  event gains `ts_source`, `observed` for a time the record carried and
  `filename` for a media time parsed from the file name (the one inference kept,
  because it is the evidence's own metadata), and `summary` carries
  `ts_source_counts` and `inferred_ts_count`. Both the CLI and the TUI timeline
  message name how many timestamps were inferred.
- **One stray `.tsv` no longer hides the rest of a dump.** `forensics parse`
  and `analyze evidence` read either the ALEAPP import or the registered
  parsers, never both, chosen by a guess that calls any directory holding any
  `.tsv` an ALEAPP export. A dump with `sms.json`, `contacts.json` and one
  unrelated `.tsv` therefore reported the TSV's single artifact as the whole
  directory: both Android families were missing from `artifacts` and from
  `failed_files`, and a truncated `sms.json` beside them produced a clean run.
  `parse_app_data_artifacts` short-circuited on the same guess, so the dump's
  unregistered JSON, XML and protobufs vanished too. Both channels now run, the
  parse summary adds `registry_artifact_count` beside `aleapp_imported_count` so
  `artifact_count` is explained rather than asserted, and an ALEAPP export's own
  metadata (`_lava_data.json`, `_lava_artifacts.db`) is skipped by name instead
  of suppressing the app-data sweep.
- **The traffic CSV carries every analysis, not the five the page renders.**
  The report's export payload was built from the display list, so the executive
  report's "Download CSV" serialised five rows for a six-analysis case. The
  technical report was worse off: it dispatched a `network-traffic` CSV builder
  that no button ever called, so its analyses could not be exported at all. The
  payload now carries the whole population, the technical report lists every
  analysis with its parse outcome and offers it as CSV, and the CSV row names
  `status` and `error` so a capture that failed to parse is not exported as an
  empty one. The AI summary prompt slices to 20 analyses, so a large case grows
  the download without growing the prompt.
- **A package past the APK display cap is exportable, not only counted.** The
  APK section capped its cards at five and offered no CSV, so a sixth package
  was named by a hidden count and reachable nowhere else in the report. The
  technical report now carries an **APK Analyses** table and `Download CSV`
  listing every merged package — risk level and score, permission score,
  exported components, findings, YARA matches, signing verdict — one row per
  package. Each row is built as flat columns in `context._apk_csv_row` rather
  than by embedding the full card payloads the page never renders, so a case
  with many packages does not bloat the report the way the card list would.
- **The report's traffic and APK rollups describe the case, not the page.**
  `_traffic_sections` capped its analyses at five and then computed
  `analysis_count`, `request_count`, `host_count` and `total_packets` from the
  capped list, so a case with twenty capture analyses reported 5 and summed five
  of them under keys that read as case-wide — with no truncation flag beside
  them. The rollup now describes every parsed analysis, with `analysis_shown`,
  `analysis_hidden_count` and `analyses_truncated` beside the totals, and the
  executive report prints `showing 5 of 20 analyses (15 beyond the display cap)`
  where the cards stop. The APK section sliced the same way and now carries the
  equivalent `apk_summary`. `summarize_acquisition` was handed the sliced lists,
  so a capture that failed to parse sat outside the acquisition section whenever
  five healthier analyses sorted above it; it now walks the whole set.
- **A failure on the status line outlasts the next announcement.** The status
  bar kept one label for messages and errors, and `set_message` wrote it as
  readily as `set_error` did, so the durable failure the 2026-10-31 fix
  introduced (`duration_ms=0` on a failed quick action) survived exactly until
  the next "Screenshot running…" or "Loaded 12 modules", which repainted the
  label in the accent colour. An error now owns the slot: a status message is
  dropped (not queued) while one shows, and only another error, the error's own
  timeout, or an explicit `set_error("")` releases it. The label's accessible
  name says `Error message` while it carries one, so a screen reader announces
  a failure as a failure.
- **A failed engine load names itself instead of presenting an empty grid.**
  The launcher caught every exception while loading the catalog, logged it and
  applied an empty module list, and the window's own apply step then announced
  `Loaded 0 modules` — a success sentence over a broken install, with every
  action answering "Engine callback unavailable". The reason now travels to the
  window, which reports `Engine unavailable: <reason>` as a durable error, and
  the failure is logged with its traceback instead of a one-line message. The
  window still appears: the grid is applied as before, it just no longer speaks
  for the engine.
- **The wordlist sandbox fails closed when its root cannot be resolved.**
  `validate_wordlist` tested containment inside one `if let (Ok(abs),
  Ok(root_abs))`, so a `DFS_WORDLIST_ROOT` with a typo, an unmounted path or a
  permission error skipped the check entirely and accepted any regular file —
  the misconfiguration was indistinguishable from the secure case, which is
  the signature of a guard that cannot fail. A root that is set but cannot be
  resolved is now a refusal (`wordlist root cannot be resolved`), and a file
  that cannot be resolved inside it is refused too, matching
  `dfs/core/path_safety.py`. A file inside a resolvable root still opens as
  before; both entry points (`dictionary_attack`, `dictionary_attack_rules`)
  share the check.
- **Closing a window during a bundle export no longer freezes the shell.**
  `closeEvent` cancelled the export and then joined its thread with a bare
  `worker.wait(5000)`, so a cancel that only lands between artifacts — one
  large artifact holds it — stopped the event loop for up to five seconds,
  twice, beside a lane wait that had just been rewritten to pump in 25 ms
  slices for exactly this reason. `ExportOrchestrator.wait_for_export` now
  joins in the same slices and the window passes its close-path pump, so the
  banner paints, timers keep firing and the wait stays cancellable. Without a
  pump it is the blocking join it always was, for callers outside the GUI.
- **An exploitation result is no longer exported as a chain-of-custody exhibit.**
  The GUI chose its report template with `"chain_summary" in result or
  "evidence_count" in result`, and every exploitation result serialises an
  `evidence_count`, so exporting an exploit run produced a document titled
  "Chain of Custody" that claimed N ledger entries, listed none, and reported
  `verification: unknown` — an assertion of custody over nothing. The template
  is now selected on `chain_summary`, the field only the custody path writes;
  an exploit result renders as the executive report it is.
- **Switching project shows the case the switch left active.** `switch_project`
  assigned `self._active_case` directly instead of going through
  `_apply_active_case`, so after "New Project" the status bar, the record
  verdict, View Manifest and the shared action context still named the previous
  case while quick actions and newly opened module windows used the new one. A
  neutral switch left the shell presenting a case the operator had just
  detached. Both branches now settle on one pending case and apply it after the
  module windows close; a reuse switch applies nothing, because the case it
  keeps is already what the shell presents.
- **A chain-of-custody exhibit names the evidence that is no longer there.** The
  exhibit's seal read "Cryptographically Verified" from the ledger's linkage
  check alone, and `_resolved_evidence` kept a vanished file's recorded SHA-256
  with no status, so a recipient was shown a hash and an all-clear for bytes
  that were not in front of them — the linkage was genuine, the inference it
  invited was not. An entry whose file is absent is now labelled `missing` (an
  entry the evidence inventory already classified keeps the status it was
  given), the payload's `verification` carries `missing_count` and
  `missing_entries`, and the text exhibit prints `Missing evidence files: N
  (names)`. The seal is worded "Ledger Linkage Verified" and says the check
  covers the ledger's own chain rather than the bytes the entries name; when
  entries are missing it drops to the muted seal and lists them in the warning
  colour, beside a red `missing` badge on the affected row.
- **A rollback journal is carved as records, not as one byte run.** A journal is
  framing around page images — a 28-byte header, then `[page number:4][page
  image][checksum:4]` per record — and the recovery scan read the whole file as a
  single run, so the last printable run of a page image continued into the next
  record's page number and checksum. SQLite seeds that checksum from a random
  header nonce, so the carved value changed between two runs over byte-identical
  evidence: the CFTT SFT-03 PERSIST case recovered
  `https://cftt.example/deleted/103` on some runs and
  `https://cftt.example/deleted/1031[J` on others, failing "not every deleted row
  was recovered" about once in twenty runs (measured 4 in 80 before the fix, 0 in
  80 after). Journals with a readable header are now scanned record by record,
  with each fragment's offset pointing at the page image byte it came from; a
  journal whose header a clean PERSIST commit zeroed is still scanned whole,
  because its page images are evidence and refusing them would lose it.
- **A bundle export can no longer destroy its own worker thread.**
  `_BundleExportWorker` was constructed with `parent=self`, so freeing the
  orchestrator destroyed the child `QThread` — including while the export it ran
  was still executing. Qt answers that with a native abort rather than a Python
  exception: the GUI suite died with `0xc0000374` (heap corruption) inside the
  `gc.collect()` of an unrelated test's teardown, at a different test on each
  run, which is why it read as a flaky interpreter problem instead of a widget
  bug. The worker is now unparented and held in `_RUNNING_EXPORT_WORKERS` until
  its own `finished` signal releases it — the retention `field_widgets` and
  `DiagnosticWorker` already use — and the orchestrator no longer deletes a
  worker it does not own.
- **A manifest artifact path that escapes the case is no longer verified inside
  it, or shipped in its bundle.** `_stored_outside_case` returned `False` for
  every relative path without reading it, so an entry such as
  `"path": "../../other-case/evidence.bin"` was joined to the case, hashed,
  reported `verified` against a hash recorded elsewhere, and written into the
  exported bundle under this case's name — a bundle that says it is
  self-contained while carrying another case's bytes. Both readers now resolve
  the path and use the existing `artifact_is_inside_case` rule: the inventory
  reports such an entry `external` and does not hash it, and
  `export_case_bundle` omits it and names it in `export_metadata.json` under the
  new `outside_registered_artifacts` key, beside
  `missing_registered_artifacts`. Registration already refused these paths, so
  only an edited or legacy manifest is affected — and evidence stored behind a
  symlink that leaves the case now reports `external` too, because the bundle
  carries the link and not the bytes. `report integrity --check` exits non-zero
  and names the problem.
- **A rogue AP whose DHCP cannot start reports failure instead of `RUNNING`.**
  `RogueAP.deploy` handed dnsmasq `--dhcp-range=192.0.2.110,192.0.2.1100,12h`;
  `1100` is not an IPv4 octet, so dnsmasq rejected the range and exited — and
  the deployment discarded that answer, reported a running access point with no
  DHCP server, and left an operator reading a client that never associated as a
  property of the target. The pool is now the named, validated `DHCP_POOL`
  (`192.0.2.110`–`192.0.2.200`), `_start_dnsmasq` waits and polls the process the
  way `_start_hostapd` does and keeps its stderr, and `deploy` stops hostapd and
  returns `FAILED` with an error naming dnsmasq when it did not stay up.
  `RUNNING` and `success=True` are set only after both processes passed their
  own check.
- **`dfs exploit auto` names a Bluetooth detection instead of reporting every
  vector failed.** `AutoExploiter._try_bluetooth` returned only a run with
  `success=True`, so a check that found the target unpatched — `success=False`,
  because a detection is not access — was thrown away and replaced by "No
  Bluetooth exploits succeeded". The first detection is now the vector's answer
  (access still outranks it), and the command prints
  `<target> is vulnerable to <CVE> — no access was obtained` instead of
  "Automatic exploitation failed". The registered `exploit-auto` artifact keeps
  `vulnerable` beside `success`, so the bundle still separates a vulnerable
  target from a clean one.
- **A Bluetooth detection reaches the TUI and the desktop result view as a
  finding.** Both surfaces dispatch `exploit.run.bluetooth` through the shared
  action callback, which answered "Bluetooth exploitation is not implemented
  yet" without ever running a check — and had it run one, the payload's
  `success: false` would have coloured the row as a failed action, because a
  detection carries no access. The action now runs every registered Bluetooth
  PoC (`--cve` narrows it to one) and returns one row per check, each labelled
  with what the run established: `compromise` (access obtained), `finding`
  (vulnerable, no access), `clear` (checked, not vulnerable), `dry_run`
  (simulated) or `failed` (no verdict). `classify_outcome` in
  `dfs/modules/exploitation/results.py` owns that rule, so the wording cannot
  drift between surfaces. The Rust TUI result view prints an **Exploit outcome**
  section from those rows and raises a detection as a warning instead of an
  info toast; the desktop result view shows an amber banner and one **Finding**
  line per detection, keeping the run exportable because it did complete. A run
  in which no check produced a verdict is still reported as a failure.
- **A Bluetooth dry run and a vulnerability detection no longer report access.**
  Both branches of the three Bluetooth PoC wrappers claimed a compromise they
  did not have: a dry run — lab mode, no device touched — returned
  `success=True` with `access_level=SHELL` (BlueBorne) or `NETWORK` (KNOB,
  Blurtooth), and a live check that found the target unpatched mapped that
  finding onto `shell_access=True`. A simulation now reports
  `access_level=NONE` with `shell_access` and `root_access` false while keeping
  `success=True` and `metadata["dry_run"]`, and a detection reports
  `success=False` with the finding in `metadata["vulnerable"]` — the same rule
  USB lock bypass and WPS already followed. Because `success` is false for both
  live outcomes, `exploit bluetooth exploit` now prints "<target> is vulnerable
  to <CVE> — no access was obtained" instead of `Exploit failed: None`, and the
  registered case artifact and the authorization trail keep `vulnerable` and
  `success=False` so a bundle still says what the run observed. The sweep for
  the same mapping found the zero-click dry run reporting `access_level="shell"`
  on the outer `ExploitResult`; it now reports `none`, with the intent kept in
  its message.
- **The desktop shell no longer freezes while a window closes or a case
  exports.** Three paths did unbounded work on the GUI thread. Closing a module
  window called `WorkerScheduler.shutdown()` inside `closeEvent`, which waits up
  to 2 s plus 8 s per lane before retaining it — and quit and the case switch
  closed the windows in a loop, so N windows with in-flight device calls froze
  the whole application, serially, with nothing on screen. The wait is unchanged
  but is now pumped: the banner and the window name the action and the target
  (`Finishing device.shell on <serial>…`), the event loop keeps painting and
  delivering results, and a **Cancel queued actions** button stops the lane at
  the action boundary — the running device call returns, the actions queued
  behind it never start. A lane that outlives the escalated wait now keeps the
  window open (a window destroyed under a live `QThread` aborts the interpreter)
  and the window closes itself when the action returns; retention moved to
  process scope, because the old per-window list died with the window whose
  thread it was protecting. **Export Bundle** runs on a worker lane and reports
  `Exporting… (n of m artifacts)` from the manifest's own count, the same button
  becomes **Cancel export** while it runs, and the archive is built at
  `<output>.partial` and renamed only on success — a cancel or a failure
  publishes nothing instead of leaving a truncated ZIP where a complete bundle
  is expected. A triage stage that outlives its five-second wait is detached from
  the closing dialog, retained at module scope and named in the log, instead of
  being destroyed with its `QThread` alive (`worker.wait()`'s return value was
  discarded).
- **A mistyped `--case-dir` no longer turns a completed exploit run into a
  traceback.** `--case-dir` only checks that the path exists, so a typo pointed
  registration at a directory with no manifest and the whole command aborted
  *after* the action had run — a finished dry run exited non-zero and its output
  file on disk was never explained. Registration now reports `… is not a case
  workspace (no case manifest was found there); … was written but not registered
  as an artifact. Point --case-dir at an existing case, or create one with `dfs
  case init`.` and leaves the result where it was written, the way the
  authorization trail already answers the same typo.
- **A `-wal` is read only after it says it is a WAL.** The recovery reader took
  any 32-byte prefix as a header and used only the page size in it, so a stale
  WAL from another database, a text file or a torn write was walked as frames and
  reported as `wal_transaction_count` — transactions the tool never observed.
  The magic (`0x377f0682` / `0x377f0683`), format version, page size and header
  checksum are validated before a frame is read, each frame's checksum is checked
  against the running pair, and the walk stops at the first mismatch while
  keeping the committed frames before it. The summary now names what happened —
  `wal_status`, `wal_error`, `wal_rejected_frames`,
  `wal_parse_stopped_at_frame` — and the console prints `WAL: not fully read —
  …` where it used to print nothing. A database whose page-1 header is
  unreadable is recovered through its sidecars with `header_unreadable: true`
  instead of being refused before the `-wal` was ever opened, and every return
  path now carries a `summary`.
- **The device panel's Shot, Logcat and Reboot buttons work.** They dispatched
  `device.screenshot`, `device.logcat` and `device.reboot` to a registry that
  implemented only `device.connect` / `.info` / `.list` / `.shell`, so every
  press answered `Unsupported action` — and the three-second banner erased the
  only sign of it. The three actions are now registered and real: the screenshot
  is captured on the device with `screencap` and pulled to `<case>/evidence`,
  where it is registered in the manifest, or to an absolute `~/DfsScreenshots`
  path when no case is open; logcat is dumped to the same two destinations; and
  a reboot is dispatched only after the panel's confirmation. A quick action now
  registers a job row, holds the busy indicator for its run, and keeps a failure
  on screen naming the error until something replaces it. All three are in the
  shipped action catalogue as well: the Rust TUI can run them, the desktop form
  gives each its own fields (a file picker for the output, a line count for
  logcat, a reboot-mode choice that is confirmed before dispatch), and
  `docs/MODULES_REFERENCE.md` lists them (15 modules, 122 actions).
- **An action that did not run no longer reports success.** Five sites answered
  from their own hope rather than the observed outcome. A host without `bleak`
  reported a connected BLE device and filled the service table from a built-in
  simulation that belongs to no device; the connection now fails naming the
  missing dependency and the table is empty (the simulation is gone, not merely
  flagged). `dfs exploit hotspot mitm` reported `RUNNING` with `success=True`
  after discarding both `_enable_ip_forwarding` and `_configure_iptables`, whose
  body returned True unless an exception escaped — a permission-denied
  `iptables` read as configured while nothing was redirected; both steps now
  return what they observed, check the command's exit status, and fail the run
  with that command's error. A failed `aireplay-ng` was recorded as "handshake
  not captured after deauth" because `_send_deauth`'s answer was discarded and
  `deauth_sent` set unconditionally; the result now records
  `metadata["deauth_sent"]` and names the deauthentication that was never sent.
  `adb backup` reported `success=True` with a named file whenever adb exited 0 —
  which it does when the on-device confirmation is declined — and now fails with
  "adb exited 0 but wrote nothing" when the destination is missing or empty.
- **APK analysis reports Android's vulnerable defaults.** A manifest that
  declared neither `android:allowBackup` nor `android:usesCleartextTraffic`
  produced no finding, so the default, vulnerable configuration was the one that
  read as clean. `allowBackup` now defaults to true and cleartext to true below
  `targetSdk 28`, each finding carrying `"defaulted": true`; an unparsed
  manifest and an unknown `targetSdk` still produce neither, because "could not
  read" is not "declared nothing".
- **An exploit's output and its refusal both reach the case record.** Every
  `dfs exploit` command wrote its JSON into a case and registered none of it, so
  `dfs case export` — which walks the manifest — shipped a bundle without the
  only written record of a high-risk action; all 29 write sites now hash and
  register their file, with the command as its source, and a source walk fails
  the build if a future site forgets. A refused attempt used to survive only in
  stderr: it is now one record in the authorization trail, written to
  `<case>/logs/exploit_refusals.jsonl` with the scope, the action id and the
  reason, and deliberately not to the case's hash-chained event store — a
  refusal touched no evidence. Every denial — `dfs exploit auto` and all 21
  vector commands, which previously printed one line and returned — now records
  the attempt and names that file on its own unwrapped line, so an operator told
  "no" can say where the "no" is written down. `dfs forensics carve` registers
  each carved file beside its summary, with the summary as its parent, so carved
  bytes travel in the bundle.
- **The examiner's signing key is created owner-only, and a private-key
  signature says which format it is.** `generate_examiner_keypair` wrote the
  unencrypted PKCS8 key with `Path.write_bytes`, which takes the process umask —
  `0644` under the usual `022` — so the key that authenticates every signed
  report and certification was readable by every account on the workstation. It
  is now created with `os.open(..., 0o600)` and narrowed by a `chmod` if an
  earlier run left it wider, through the same `write_private_key` the snapshot
  key already used (moved to `dfs.core.security`). Separately, `--private-key`
  signatures are raw RSA-PSS bytes but were named `<document>.asc` and reported
  `"armor": true`, so a verifier that trusts the suffix — gpg does — rejected a
  valid signature. The RSA branch now writes `.sig` and reports
  `"armor": false`; only the GPG branch produces ASCII armour, and only it
  writes `.asc`. **A script that looks for `*.asc` beside a report signed with
  `--private-key` must look for `*.sig` instead.**
- **`dfs analyze evidence` names an artifact it could not decode.** The command
  called `parse_directory_as_aleapp` without the `failed_files` list 1.4.1 added,
  so a dump holding a truncated `sms.json` beside a valid `contacts.json`
  produced a clean artifact list and exit 0 while `dfs forensics parse` on the
  same directory said `1 failed file(s)`. The list is now passed through, the
  payload carries `failed_files` with the path, parser id and error for each one,
  and stderr names them — `1 failed file(s): sms.json [android-sms]
  JSONDecodeError: …` — leaving the JSON payload on stdout untouched for a
  script that reads it. The TUI's `analyze.evidence` action reports the same
  count in its message and records the entries in the case artifact's metadata.

## [1.4.1] - 2026-11-03

### Fixed

- **Every version statement agrees again.** The 1.4.0 bump moved the four
  manifests, `dfs/__init__.py` and `kokertechdfs/__init__.py`, but left the
  PowerShell module's `ModuleVersion`, the README badge, the user manual's own
  version line and its illustrative console header at 1.3.0, and left the `dfs`
  entry in `uv.lock` and both `dfs-core`/`dfs-tui` entries in the fuzz lock
  behind too — so on the 1.4.0 tree `uv sync --locked` refused a stale lock, and
  without the flag it installed a record that said 1.3.0. All of them now state
  1.4.1, and `uv lock --offline` and
  `cargo metadata --offline` were what produced the lock diff rather than a
  hand edit.

- **Forensics reports distinguish unreadable evidence from absent evidence.**
  Registered artifact parse failures are named, scan omissions caused by size
  or item caps are disclosed, and timelines retain valid events when another
  source or the case manifest cannot be read. CLI and TUI summaries and case
  metadata expose the resulting failures and limits.

- **A timeline inherits the failures of the parse report it reads.** A
  `parsed_artifacts.json` whose `summary.failed_files` named unreadable evidence
  reached the timeline as a source with `status: "empty"` beside
  `event_count: 0`, and a capped scan was dropped the same way; the source row
  now reads `failed` with the failed files and the reached cap as its reason. A
  second file matching an artifact family is still read after the first one
  parses, so its parse failure is named instead of vanishing, and a case-relative
  artifact path is resolved against the case root rather than the working
  directory.

- **A memory search or heap dump whose input contains a quote runs.** Both
  generated Frida scripts interpolated operator input inside single quotes, so
  `--pattern "don't"` produced a JavaScript `SyntaxError` that the runtime
  reported as `status: "warn"`, `timed_out: true`, `hit_count: 0` — a broken
  script indistinguishable from a scan that ran out of time — and a backslash
  silently changed the needle. Pattern, pattern type, protection and the
  heap-dump output path are now interpolated with `json.dumps`.

- **A parsed HTTP request line no longer claims `https://`.** `_request_url`
  prefixed every request line with `https://`, so the stored URL, endpoint
  pattern and fingerprint all stated TLS for traffic the capture showed in the
  clear — and because every synthesised URL began with `https`, the "Cleartext
  HTTP requests were observed" review note could never fire. The scheme is left
  off a bare request line with `scheme_inferred: true` (and kept when the line
  carries an absolute URL), and the note reads that flag.

- **A triage over ADB-over-TCP registers its summary.** The summary filename used
  the raw serial, and a TCP serial is `host:port` — `:` is illegal in a Windows
  filename, so `write_text` raised, the `OSError` branch logged a warning, and a
  whole triage run produced no summary and no artifact while the UI said it
  completed. The name is now built with `safe_record_name` (moved to
  `dfs/core/path_safety.py` as the one copy the GUI, the CLI and the exploit
  commands share) and a failed save sets an error status instead of a log line.

- **A seal verified beside the signature no longer reads as `verified`.** When
  the path recorded in a custody seal was gone, `verify_artifact_seal` silently
  switched to a file of the same name next to the `.sig` and answered
  `verified` — a verdict about a path the seal never named, so a copy the
  examiner placed there passed for the original. The fallback stays, because a
  moved case is not tampering; the verdict is now `verified-elsewhere` and names
  both `recorded_path` and `verified_path`.

- **The TUI's integrity report says everything the CLI's does.**
  `report.integrity` kept its own copy of the plain-text renderer, and that copy
  stopped at three verdicts the CLI prints — external artifacts, the audit trail
  and the case record — so a broken audit trail read as a clean case from the
  TUI. It also indexed the summary directly, so a payload without a key raised
  `KeyError` instead of printing. Both surfaces now call one
  `render_integrity_text` with `.get` on every field, and a payload with no
  summary block still fails loudly.

- **A multi-feed IOC sync imports every feed, not only the first.**
  `sync_ioc_feeds` wrote each feed's state through one connection without
  committing inside the loop while `add_iocs` opened a second connection per
  feed, so the second feed's insert waited five seconds and was recorded as
  `status: "error"`, `database is locked`. With the usual two-feed config half
  the indicator set never landed while the run reported success. The sync now
  writes through one connection and commits per feed, and a feed that fails
  rolls back its partial rows before its error is recorded.
  `test_two_feeds_in_one_sync_do_not_lock_each_other_out` is the former
  reproducer.

- **The PowerShell module's fallback invocation runs at all.** When `dfs` was not
  on PATH, `Get-DfsCommand` answered the string `'python -m dfs'` and every
  cmdlet invoked that one name as an executable, so on the one host the fallback
  exists for each cmdlet threw — and `Get-DfsDevices` swallowed the throw into
  `@()`, making a failed listing look like no device attached. The command is now
  a token array (`@('python','-m','dfs')`) splatted through a new `Invoke-DfsExec`,
  and `Invoke-DfsJson` splits a multi-word command (`device list`) into separate
  arguments instead of passing one. `tests/unit/test_powershell_module.py`
  executes the real module under `pwsh` with a stand-in `python.cmd` and reads
  the argv it received.

- **A `--sign` report that produced no signature no longer exits 0.**
  `report chain-of-custody --sign` and `report certify --sign` recorded the
  signer's status in the artifact metadata and did nothing else with it, so a
  host without GPG wrote an unsigned document, printed its path and exited 0 —
  the exit code a script reads said "signed". Both commands now name the reason
  (`gpg-not-found`, `gpg-sign-failed`, `rsa-sign-failed`) on stderr and exit 1,
  and `certify` keeps exit 2 when the case record is also broken. The TUI's
  `report.chain_of_custody` returns `ok: False` for the same case. The document
  is still written and still registered with `signature_status: unavailable`, so
  the trail shows what happened.

- **Rapid Triage runs four checks, all of which exist.** The wizard staged
  `security.sweep` (no such action anywhere in the tree) and `crypto.wallet`
  (the action is `crypto.wallets`), so two of its five steps failed on every run
  and the operator found out by watching them fail. Stage 3 now dispatches
  `security.app_sweep`, the device sweep it described. The wallet stage is
  removed rather than renamed: `crypto.wallets` requires a local database `path`
  that a serial-based wizard cannot supply, so renaming would have swapped one
  dead stage for another. A GUI test now checks every stage id against
  `build_action_registry()`.

- **A partly-read case states its real number of unreadable sources, not the
  50-item display cap.** `collect_acquisition_failures` stopped walking a report
  payload at 50 and `summarize_acquisition` published that slice length as
  `failed_count`, so a case with 80 unreadable sources reported "partial: 50
  sources unreadable" — the one sentence that proves a case was partly read said
  the cap. The walk now visits the whole payload and reports `failed_total`, with
  `failures_truncated` and "(showing 50 of 80)" when the detail slice is
  smaller; the report's acquisition section appends "... and N more not listed"
  after the ten details it renders. The walk is breadth-first, so a deep branch
  can no longer crowd a top-level failure out of the list. Pinned by
  `tests/unit/test_acquisition.py::test_the_reported_failure_count_is_the_whole_payload_not_the_display_cap`,
  `::test_the_display_slice_keeps_the_shallowest_failures_first` and
  `tests/unit/test_report_partial_acquisition.py::test_a_case_over_the_display_cap_states_the_real_failure_count`.

- **The recovery summary's byte totals count the sidecars, so `scanned_bytes`
  is the evidence actually read.** `size_bytes` and `scanned_bytes` described
  the main database file only, while `-journal` and `-wal` are scanned as
  sources of their own: CFTT's SFT-03 WAL action reported 4,096 bytes read where
  the `-wal` was 498,552 of the 502,648 bytes that produced every value, and a
  sidecar cut at `--max-bytes` left `truncated: false` on a partial run. Both
  totals now sum over the database and each sidecar present, and `truncated` is
  true when any of them was cut. NIST's `sft-03-WAL` file reads
  242,080 of 242,080 (176,128 + 65,952). The `--max-bytes` help and the manual
  now say the budget is per evidence file. Pinned by
  `tests/unit/test_forensics_recovery.py::test_the_summary_counts_the_sidecars_the_scan_read`,
  `::test_a_budget_cut_in_a_sidecar_truncates_the_totals` and
  `tests/conformance/test_cftt_sqlite_recovery.py::test_the_scan_budget_is_reported_as_truncation`.

- **The SQLite analysis reports the file header's journal version instead of
  passing the opened copy's mode off as the file's.** `PRAGMA journal_mode` was
  asked of the private read-only copy the analysis opens, so a WAL database whose
  `-wal` SQLite checkpointed and removed on clean close — the state an app
  leaves, and the state CFTT's header action leaves after `.quit` — reported
  `delete` while its header still said WAL. The payload now carries
  `header_journal_mode` (`wal` / `rollback`) with the header's `write_version`
  and `read_version` beside the unchanged connection value, and
  `journal_mode_source: "connection"` says which question that value answers;
  the command prints one line when the two disagree. `delete`, `truncate`,
  `persist` and `off` all write header version 1, so a closed file reports
  `rollback` rather than a mode it cannot know. Closes gap G-1 of the CFTT
  self-run and moves its SFT-01 verdict to as expected. Pinned by
  `tests/unit/test_forensics_sqlite_analyzer.py::test_the_header_journal_version_is_reported_beside_the_connections`
  and `tests/conformance/test_cftt_sqlite_recovery.py::test_sft01_the_header_journal_version_is_reported`.

- **A capped SQLite recovery says it was capped.** `--max-fragments` stopped the
  scan and the summary reported a `fragment_count` equal to the cap with
  `truncated: false` — the byte budget's answer — so a capped scan was
  indistinguishable from a census of the database, which is exactly what CFTT
  SFT-03 (CA-11, "all recoverable rows") asks for. The summary now carries
  `max_fragments` and `fragment_cap_reached`, each source is asked for one
  fragment past the cap so "more remain" is observed rather than inferred from
  the count matching the limit, and `dfs forensics recover`, its case metadata,
  the TUI callback and the TUI's result context all repeat the cap. Closes gap
  G-2 of the CFTT self-run. Pinned by
  `tests/unit/test_forensics_recovery.py::test_a_fragment_cap_says_it_was_reached`
  and `tests/conformance/test_cftt_sqlite_recovery.py::test_a_fragment_cap_says_it_was_reached`.

### Added

- **A WAL's transactions are reported in order, each with its frame range.**
  CFTT SFT-08 asks a tool for "the sequence of transactions"; the recovery
  payload listed frames, so a reader had to know that bytes 4–8 of a frame
  header carry the database size after a commit before it could tell where one
  transaction ended and the next began. Frames now carry `commit` and
  `db_pages_after_commit`, the payload carries `wal_transactions` (index, frame
  range, byte range, page range, pages committed, and `committed` — false for a
  tail the log never finished), the summary carries `wal_transaction_count` and
  `wal_committed_transaction_count`, and `dfs forensics recover` prints
  `WAL: 3 transactions (3 committed): frames 0-1, frames 2-114, frames 115-120`.
  The generated SFT-03 action reports its creation, insert and delete/modify
  commits; NIST's `sft-03-WAL` file reports one transaction over frames 0–15
  ending at database size 43 pages. SFT-08 stays **partially** met: a WAL frame
  records no time, so the sequence is reported and the timeline is not
  attempted, and the report's section says why. Pinned by
  `tests/unit/test_forensics_recovery.py::test_the_wal_transactions_are_reported_with_their_frame_ranges`,
  `tests/unit/test_forensics_cli_commands.py::test_recover_reports_the_wal_transaction_sequence`
  and
  `tests/conformance/test_cftt_sqlite_recovery.py::test_sft08_the_wal_transaction_sequence_is_reported`.

- **The CFTT cases also run against NIST's own `cfreds` SQLite data sets, and
  the report records where the tool fails them.** The first self-run used
  generated fixtures because NIST's data sets were not downloaded; they are
  public, behind a single-page portal whose API lists them
  (`https://cfreds.nist.gov/api/datasets`, then a Drive folder per data set), so
  `tests/conformance/test_cftt_cfreds_datasets.py` now runs SFT-01, SFT-03 and
  SFT-05 against the three folders NIST ships — 23 files, 412,379,453 bytes —
  when `DFS_CFREDS_SQLITE` points at them, and skips with the reason when it does
  not. On NIST's files SFT-01 and SFT-05 are met: the header's journal version is
  the only way to tell a checkpointed WAL file from a rollback one, and the BLOB
  data set reports all six documented types. SFT-03 is **not** met: NIST deletes
  100 `invoice_items` rows and modifies 100 more, every column of that table is
  an integer or a real, so the `-wal` frames and `-journal` are read and yield
  nothing while 545 and 551 fragments come from the live tables. That is
  evidence for gaps G-3 and G-4, and the report's section 5 states it as
  not-as-expected rather than repeating the generated-fixture pass.

- **The 100 rows NIST deletes are still in its evidence, which places SFT-03's
  failure in the reader rather than the data set.** "Recovered none of them"
  reads the same as "they are not there", so
  `tests/conformance/test_cftt_cfreds_datasets.py` now decodes `invoice_items`
  at page level (`_sqlite_cell_probe.py`) and finds all 100 deleted
  `InvoiceLineId`s in both variations: in the WAL files they are still *live
  cells* of the database file, because the delete exists only in the `-wal`,
  and in the PERSIST files they sit in the `-journal`'s 14 pre-image page
  records, whose header SQLite zeroed after the commit. The engine recovers
  none of them because it reads printable runs and an all-numeric table has
  none; the rows themselves were never lost. Report §5.4.1 records the
  measurement, and NIST's WAL section lists id 2144 twice and 2145 never — the
  PERSIST list is the one the suite transcribes.

- **The CFTT Federated Testing SQLite data recovery cases run in the suite, and
  the first self-run report is in the tree.** NIST's SQLite module states eight
  test cases and thirteen core plus eight optional assertions; nothing here had
  ever been measured against them, so "it recovers deleted records" was an
  assertion with no artifact behind it. `tests/conformance/test_cftt_sqlite_recovery.py`
  transcribes SFT-01..08 (three header actions across WAL/PERSIST/OFF, schema
  reporting, 100 deleted and 100 modified rows out of 10,000, per-element source
  file and offset, schema metadata) and runs them through `dfs forensics sqlite`
  and `dfs forensics recover` with generated fixtures whose recovery is counted
  by identity. `docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` records the
  verdicts — SFT-02, 03, 04 and 05 as expected; SFT-01, 07 and 08 partially;
  SFT-06 not available — and the four gaps behind them: the journal mode is the
  opened copy's rather than the file header's, `--max-fragments` is not reported
  as a cap, recovered values are not rows, and no fragment names its table. The
  case-to-verdict table lives in the test module, and a test reads the report and
  fails when the two disagree. A self-run report is not a NIST-issued one, and
  the document says so where it also says what was substituted for NIST's data
  sets. Pinned by `tests/conformance/test_cftt_sqlite_recovery.py`.

## [1.4.0] - 2026-10-30

### Added

- **A tag now publishes the wheel and sdist to PyPI, with provenance.** The
  `release` job attached four assets to a GitHub release, but no distribution
  ever reached an index: `pip install dfs` installed nothing, and "the shipped
  package" was whichever wheel someone had built by hand. A `publish` job now
  runs on the same `v*` tag, after `release`, and uploads through PyPI's trusted
  publishing — the workflow's OIDC token is the credential and PyPI's
  trusted-publisher entry names this repository, `ci.yml` and the `pypi`
  environment, so no API token exists to leak. It downloads the `release-<tag>`
  artifact rather than rebuilding, re-checks `SHA256SUMS` against the files it
  received, and stages only `dist/dfs-*.whl` and `dist/dfs-*.tar.gz` for upload,
  so the Windows bundle attached to the GitHub release cannot reach PyPI and a
  stray wheel from an earlier build cannot ride along in the directory. Both
  files carry a build-provenance attestation (`actions/attest-build-provenance`,
  verifiable with `gh attestation verify`), and `attestations: true` publishes
  PEP 740 provenance to PyPI itself, so an installer can check the download
  against the commit it was built from. `scripts/check_bundle_version.py --tag`
  gates the job on the tag naming the version in `pyproject.toml` — a `v1.4.0`
  tag over a 1.3.1 tree would otherwise upload dfs-1.3.1 under a release called
  v1.4.0, and PyPI would accept it. Pinned by `tests/unit/test_release_publish.py`
  and four `--tag` cases in `tests/unit/test_bundle_version_gate.py`.

- **`dfs report certify` emits the FRE 902(14) certification a tender needs.**
  The tool could re-hash a case and sign a report, but nothing produced the one
  document the rule describes: a statement of the process of digital
  identification, naming the examiner, the program and its version, the UTC
  window the evidence was collected in, and one SHA-256 pair per artifact — the
  hash recorded at registration beside the hash of the bytes re-read at export.
  The document is written as canonical JSON (sorted keys, compact separators,
  UTF-8) and carries a `digest` over its own body, so `--sign` (GPG;
  `--gpg-key-id` selects a key) or `--private-key` (RSA) produces a detached signature over
  exactly the bytes an examiner keeps, and the signature file is registered as
  `certification-signature`. The window is derived from the record (case
  creation, artifact collection, job start/end) unless `--window-start`/
  `--window-end` state it — a warrant interval is a legal fact, not a property of
  the case store — in which case the payload says `window.source: examiner`; a
  value with no offset is read as UTC and an interval that runs backwards is
  refused with exit 2 before anything is written. The command's exit status is
  the case record's verdict on the `report integrity --check` vocabulary (0
  verified, 1 not verified, 2 invalid), and drifted evidence is certified as
  drifted — `artifacts[].status`, `verdict` and `advisory` say so — rather than
  being refused a document or written as a clean one. Pinned by
  `tests/unit/test_report_certification.py`, which also proves the digest covers
  the body and that signing does not change it.

- **`forensics timeline` pages a long case with `--since`/`--until` instead of
  only capping it.** The command could return the newest 5,000 events but had no
  way to ask for an earlier day, so a case larger than the cap could only be
  narrowed by reading the JSON by hand. Both bounds are inclusive and take epoch
  milliseconds or an ISO-8601 instant; an ISO-8601 value with no offset is read
  as UTC, and the command prints the resolved window (`Timeline window: … to …;
  3 of 6 events fall outside it`) so that assumption is visible rather than
  implied. Events outside the window are counted in `out_of_window_count`, which
  keeps the payload's accounting total: `event_count + hidden_count +
  out_of_window_count` is `total_event_count`, so a deliberate window and an
  accidental cap stay distinguishable. An inverted window is refused with exit 2
  instead of writing an empty report that would read as no activity, and an
  unparseable bound names the flag rather than silently dropping the bound.
  Pinned by `tests/unit/test_forensics_timeline.py` and
  `tests/unit/test_forensics_cli_commands.py`.

- **The TUI's Timeline action can set the event cap.** `--max-events` existed on
  the command line only, so the TUI reported the 5,000-event cap but could not
  change it. The forensics catalogue now prompts for `max_events` (default
  5000), and the callback passes it through — a blank field leaves the engine's
  default in place instead of becoming `max_events=0`, and a non-positive value
  is rejected. The regenerated `action_field_specs.py` carries the field for the
  desktop forms too. Pinned by `tests/unit/test_tui_callback_action_matrix.py`
  and `tests/unit/test_field_specs_drift.py`.

- **The bundle gate compares the frozen `--version` with `pyproject.toml`.** The
  bundle job ran `dist/<bundle>/dfs.exe --version` and checked only that it
  exited 0, so a bundle frozen before the version bump passed every gate that
  looked at it: one built at 1.2.0 was sitting in `dist/kokertechdfs` beside a
  1.3.0 wheel and sdist while both the artifact and the changelog said 1.3.0.
  `scripts/check_bundle_version.py` now asks each executable and compares both
  numbers its line carries — the product version and the engine version, since
  `dfs.__version__` and the bundled `dfs_core` can be frozen apart — with
  `[project].version`, and the `bundle` and `release` jobs run it before the
  bundle is uploaded or attached. A disagreement exits 1, naming the version the
  binary reports and the one `pyproject.toml` owns; an executable that is absent,
  will not start, exits non-zero or prints something that is not a version line
  exits 2, because a check that could not measure the bundle is not a pass.
  Pinned by `tests/unit/test_bundle_version_gate.py`, which covers all three
  outcomes plus a `1.3.0` bundle whose engine reports `1.2.9`.

- **The packaging job compares the wheel's installed `--version` with
  `pyproject.toml`.** It installed `dist/dfs-*.whl` in a throwaway venv, ran
  `dfs --version` and printed the line without comparing it, so a wheel left in
  `dist/` from an earlier version passed the same way the stale bundle did.
  `scripts/check_bundle_version.py --exe <venv>/bin/dfs` now reads
  `[project].version` and requires both numbers the line carries to match it,
  exiting 2 when the console script is absent or prints something that is not a
  version line. Pinned by `tests/unit/test_bundle_version_gate.py`, including
  the wiring assertion that the step no longer prints the line and calls nothing.

### Fixed

- **A sampled `undated_items` list no longer looks like the whole list.** The
  timeline report returned `undated_items[:40]` beside `undated_item_count: 60`
  and nothing said which number described what, so a reader had to subtract to
  discover the list was a sample — the same silent cut the event cap had, one
  field over. The payload now carries `undated_truncated`, `undated_hidden_count`
  and `undated_max_items`, and both surfaces say `Undated items truncated:
  showing 40 of 60 items (20 omitted)`; the artifact metadata records the marker
  too. Pinned by `tests/unit/test_forensics_timeline.py`,
  `tests/unit/test_forensics_cli_commands.py` and
  `tests/unit/test_tui_callback_action_matrix.py`.

- **A capped timeline keeps the newest events and says how many it dropped.**
  `build_timeline_report` cut the sorted list with `events[:max_events]`, so a
  case with 9,000 events returned the **oldest** 5,000 and dropped the most
  recent ones — the part a timeline is read for — and the payload carried no
  sign that anything was missing, because `event_count` read 5,000 either way.
  The cap now keeps the newest events and reports what it left out: `truncated`,
  `hidden_count`, `total_event_count` and the `max_events` in force, so the total
  is `event_count + hidden_count`. `forensics timeline` gains `--max-events`
  (`IntRange(min=1)`, default 5000, previously unreachable and invisible) and
  prints `Timeline truncated: showing the newest N of M events (K oldest
  omitted)`; the TUI callback reports the same in its message and artifact
  metadata instead of "Wrote 5,000 events". Pinned by
  `tests/unit/test_forensics_timeline.py`,
  `tests/unit/test_forensics_cli_commands.py` and
  `tests/unit/test_tui_callback_action_matrix.py`.

- **A carved file appears only once it is complete.** `carve_deleted_files`
  wrote each matched region straight to its artifact path, so a read that failed
  on the third of twelve blocks left a truncated `carved_000_jpg.jpg` where a
  complete one belongs, and nothing in the result said it was short — the file
  was indistinguishable from a whole carve, and the CLI registers the output
  directory as case artifacts after the call returns. Each region is now written
  to a sibling `.{name}.part` and published with one `os.replace` once every byte
  has arrived, which is the rule `adb pull` already follows for an acquisition; a
  short copy discards the partial and raises `CarveError` naming the artifact,
  the expected and received byte counts and the source offset. Each file
  publishes independently, so one failed match keeps the matches already carved.
  Reproduced: an injected read failure on the third block used to leave a
  1,048,576-byte file of a 3 MiB match and now leaves the output directory empty.
  Pinned by `tests/unit/test_forensics_carving.py` and
  `tests/unit/test_forensics_cli_commands.py`.

- **`forensics recover` and `forensics carve` stream the input instead of
  reading it whole, so memory no longer scales with the evidence.** Both
  scanners called `read_bytes()` on the entire file before `max_fragments` /
  `max_matches` applied — those cap the result, not the read — so a 256 MiB
  input peaked at 256 MiB, 1:1, and a 4 GiB `userdata` image was a 4 GiB
  allocation and a `MemoryError` that explained nothing. Both now read through
  a bounded window (`SCAN_CHUNK_BYTES`, 8 MiB, with 64 KiB carried across a
  boundary so a run that straddles it is still read whole): the database is
  scanned segment by segment, its pages and WAL frames one page at a time, and a
  matched region is copied to its carved file in 1 MiB blocks. Measured on a
  512 MiB image with a JPEG at its last kilobyte: carved in 2.3 s at a 16 MiB
  peak, against the 512 MiB the old read would have held; a 16/32/64/256 MiB
  database peaks at 24.44 MiB at every size.

  The ceiling that used to guard that read is gone with it, because there is no
  longer an allocation to bound, and refusing a multi-gigabyte image was the
  whole problem. `--max-bytes` is now a **scan budget**: the scan examines that
  many bytes and the result says it was cut short (`summary.truncated`,
  `scanned_bytes`, `size_bytes`, `budget_bytes` for `recover`; `truncated`,
  `scanned_bytes`, `size_bytes`, `budget_bytes` for `carve`), so a partial scan
  cannot read as a complete one. `recover` and `carve` print the same fact on
  the console, the case record's artifact metadata carries it, and the journal
  and WAL read beside a database obey the same budget, each marking itself
  `truncated`. `forensics recover` also now offers `--max-fragments`, which the
  engine always accepted and the command never exposed. Pinned by
  `tests/unit/test_forensics_recovery.py`,
  `tests/unit/test_forensics_carving.py` and
  `tests/unit/test_forensics_cli_commands.py`, including a `tracemalloc`
  assertion that a 4 MiB input is scanned with a 64 KiB window.

- **A report node whose parent was cut by the chain cap says so.** The Evidence
  Chain draws at most 60 artifacts, and a child whose parent fell outside that
  window held a correct `is_root` of false but still rendered as a plain box with
  no incoming edge — the same picture as an artifact whose parents were never
  registered, which is what "source artifact (no parents)" is supposed to mean.
  Such a node now carries a dashed stub edge, an accessible label and tooltip
  naming the count of parents outside the cap, the summary above the graph says
  how many parent links point outside it, and the legend has an entry for the
  case. Pinned by
  `tests/unit/test_reporting_html.py::test_a_capped_parent_is_marked_not_drawn_as_a_root`.

- **The engine-only PyInstaller spec names the setup step when the engine is
  missing.** `packaging/dfs.spec` started importing the CLI's lazy command table
  when the engine-only bundle gained its command groups, which put the bare
  `ModuleNotFoundError` the GUI spec had already fixed into the sibling build: a
  maintainer building from a checkout without the engine installed got a
  traceback from inside the spec instead of a sentence naming the repair. Both
  specs now raise a `RuntimeError` naming `pip install -e .` and `maturin
  develop`, and the guard tests run the block as written in each spec. Pinned by
  `tests/unit/test_packaging_specs.py`.

- **The 80% coverage floor lives in one place.** `[tool.coverage.report]` carried
  `fail_under = 80` while the `pytest` step also passed `--cov-fail-under=80`, so
  a local `--cov` run and the CI run read two copies of one number that could
  drift. The flag is gone; a 28.50% run still exits 1 with `FAIL Required test
  coverage of 80.0% not reached`, so the gate is unchanged.

## [1.3.0] - 2026-10-28

### Fixed

- **The source distribution carries its release notes and its licence.**
  `uv build` produced an sdist holding the Python packages and the Rust crate but
  neither `CHANGELOG.md` nor `LICENSE`: maturin ships what the module path, the
  Cargo package and `[tool.maturin] include` name, and that list named only the
  CLI globs, so a reader compiling the sdist could not see what changed in the
  version they had, and the GPL-3.0 text the wheel declares was absent. Both
  files are now included for the `sdist` format, and
  `test_the_sdist_ships_the_changelog_and_the_licence` fails when the declaration
  or a file it names goes missing. Verified by rebuilding `dfs-1.3.0.tar.gz`:
  426 members, `CHANGELOG.md` byte-identical to the repository copy, `LICENSE`
  present at 674 lines.

- **The GUI wheel now contains the GUI.** `kokertechdfs/pyproject.toml` sits
  inside the package it describes, and `[tool.setuptools.packages.find]` searched
  below the project root, so the build produced a wheel holding only
  the entry-point script and its metadata; a clean `pip install kokertechdfs`
  then died on `ModuleNotFoundError: No module named 'kokertechdfs'` before it
  ever reached the engine import that REL-6 was about. The layout is now declared
  (`package-dir`, an explicit four-package list, and the `resources/` icons,
  logo and fonts as package data), and
  `test_the_gui_wheel_ships_every_package_in_the_tree` fails when the list and
  the tree disagree. Verified by installing the GUI into an empty virtualenv,
  where one `pip install` pulled the engine wheel beside it and
  `kokertechdfs --version`, `import kokertechdfs.exports` and an offscreen
  `create_app()` all exit 0.

- **A wallet lookup that failed is no longer reported as an address with no
  funds.** `lookup_wallet_address` caught every provider exception and returned
  `balance=None, tx_count=None, raw={}`, and `list_wallet_transactions` returned
  `[]` from the same handler, so a timeout, a rate-limit answer and a genuine
  zero-balance address produced the same object — the failed-versus-empty
  confusion this tool exists to avoid. `WalletLookup` now carries `status`
  (`ok` / `empty` / `failed`) and `error`, an unsupported coin is `failed` with
  its reason, and the transaction call returns `WalletTransactions` (a `list`
  subclass, so the TUI payload stays a JSON list) carrying the same status. The
  TUI reports the failure as an error instead of "no transactions". Pinned by
  `tests/unit/test_wallet_lookup.py`.

- **A feed sync no longer resets an indicator's `first_seen`.** The IOC upsert
  used `INSERT OR REPLACE`, which deletes the conflicting row and inserts the
  current sync time, so `first_seen` held the last import and `list_iocs`'s
  `ORDER BY first_seen DESC` was an import order. The upsert is now
  `ON CONFLICT(ioc) DO UPDATE SET kind = excluded.kind, source =
  excluded.source, first_seen = MIN(iocs.first_seen, excluded.first_seen)`:
  labels refresh, the earliest sighting survives, and an earlier stamp in a new
  payload still improves the record. Pinned by `tests/unit/test_ioc_db.py`.

- **A feed's own timestamp dates its indicators, and the row says which clock it
  used.** Every loader stamped `first_seen` with the import time, so an OTX pulse
  created three months ago was stored as seen today, and `ORDER BY first_seen
  DESC` was an order of when Dfs ran rather than when an indicator appeared. OTX
  records read the indicator's `created`, then the pulse's; STIX and TAXII
  objects date their indicators from `created`, else `modified`. The stored value
  now carries its provenance in `first_seen_source` — `feed` when the payload
  said when, `import` when only this run's clock was available (`raw_url` text
  feeds), `unknown` for a row written before the column existed, rather than
  guessing — and a re-import keeps the provenance of the timestamp it keeps.
  `dfs intel stix --db` and `dfs intel taxii --db` date a row the same way a feed
  sync does, so one database cannot mean two things by the same column; `dfs
  intel ioc-db-list` shows the field. Pinned by `tests/unit/test_ioc_db.py` and
  `tests/unit/test_intel_cli_commands.py::test_intel_stix_dates_a_db_row_by_the_bundle`.

- **A STIX or TAXII body that cannot be parsed is a failed feed, not
  intelligence.** Both loaders fell back to text mining over the raw response, so
  an HTML login page, a truncated JSON body or a bundle shape the parser rejects
  became "imported" indicators mined out of the error text. The parse failure is
  now recorded (`ioc_feed_parse_failed` in the log, the reason in the caller's
  `errors` list) and no indicators are returned, so the feed's sync row reads
  `error` instead of `updated` with a count of zero. A `raw_url` feed still mines
  text, because a text document is what it asked for. Pinned by
  `tests/unit/test_intelligence_cve_ioc_vt.py::test_ioc_stix_and_taxii_reject_unparseable_bodies`.

- **An audit-trail write that failed after an operation ran says so.**
  `AuditTrailError` was a `RuntimeError`, so a live handshake capture whose case
  record could not be written reached the CLI's generic handler and printed
  `Unexpected error while running dfs exploit wifi handshake-capture` — which
  says neither that the action happened nor that the record did not, and invites
  an operator to repeat a deauthentication that already ran. It now derives from
  `DfsError`, so its own sentence reaches the terminal: "the operation ran but
  its record could not be written to the case at …". Pinned by
  `tests/unit/test_exploit_case_audit.py::test_the_cli_reports_a_trail_failure_by_its_message`.

- **`dfs forensics sqlite` says when the table list was capped.** The analysis
  reads `sqlite_master` with a limit, so a 500-table database was printed as a
  200-table one with nothing to distinguish the missing 300 from tables that
  never existed. The summary now carries `truncated` and `hidden_count`, and the
  console line and the TUI panel say `showing 200 of 205 tables (5 omitted)`
  instead of the visible count alone; the registered analysis metadata records
  both keys beside `table_count`. Uncapped databases print exactly what they did
  before. Pinned by `tests/unit/test_forensics_sqlite_analyzer.py`.

- **An extraction row names the columns its database did not expose.** Every
  parser's schema ladder substitutes `NULL` for a column it cannot select, and
  only the SMS and contacts rows said so. Browser history, downloads, cookies,
  saved logins and bookmarks, and Telegram and Signal messages now carry
  `missing_columns`, so an unreadable payload or title is distinguishable from a
  stored NULL in the JSON and in the report. Every ladder keeps its
  `ORDER BY date DESC`, and where a rung has to drop the sort key the missing
  column is in `missing_columns`, so the reordering is visible. Pinned by
  `tests/unit/test_extraction_sms.py`, `test_extraction_browser.py` and
  `test_extraction_messaging.py`.

- **The HTTP rate limiter no longer serialises requests to different hosts.**
  The per-host wait is computed under the lock, the slot is reserved, the lock is
  released, and only then does the caller sleep, so one host's interval no longer
  queues every other host's request behind it; two same-host calls still start at
  least `min_interval` apart. Pinned by
  `tests/unit/test_core_http.py::test_rate_limit_concurrent_hosts_do_not_serialise`
  and its same-host twin.

- **The default report shows the case-record verdict.** `dfs report generate`
  writes the technical template unless `--template executive` is asked for, and
  while the executive report's evidence-chain tab gained a `Case record:` badge
  beside `Chain of custody:`, the technical report had neither: a case whose
  audit trail no longer verified rendered under a seal reading "Forensic
  Cryptographic Integrity Verified", with the problem only as an advisory note.
  The seal now carries both verdict badges, taken from `integrity.summary` — the
  same values the executive tab reads — so a reader of the default report sees
  `Chain of custody: verified` beside `Case record: invalid`. Pinned by
  `tests/unit/test_record_verdict_surfaces.py`, which fails against the previous
  template.

- **The technical report's seal names the hashes it checked.** The seal above the
  artifact inventory read "Forensic Cryptographic Integrity Verified" (or, on
  drift, "Evidence Verification Warning"), which a reader takes as a verdict on
  the case — and with the record badge now inside the same seal, one report
  could carry `Case record: invalid` under a line announcing forensic
  integrity. The heading now states the seal's own subject: `Artifact Hashes
  Verified`, `Artifact Hash Mismatch`, `No Artifact Hashes to Verify` when the
  inventory is empty, and `Artifact Hashes Not Verified` when no integrity
  report was produced. The case-level verdicts stay on the two badges. Pinned by
  four tests in `tests/unit/test_record_verdict_surfaces.py` and checked end to
  end through `dfs report generate`.

- **The executive report's seal names the custody chain.** Its heading read
  "Forensic Chain Integrity Verified" ("Forensic Evidence Tampered / Incomplete"
  on drift), which is a verdict on the whole case, while the evidence-chain tab
  beside it can print `Case record: invalid`. The seal renders the custody
  verdict, so the heading now claims only that: `Chain of Custody Verified`,
  `Chain of Custody Invalid`, `Chain of Custody Unverified`, `No Chain of
  Custody to Verify` for an empty inventory, and `Chain of Custody Not Verified`
  when no integrity report was produced. The sentence under it follows the same
  states instead of printing "ALL CLEAR" over an empty case, and the case-level
  verdicts stay on  the chain tab's badges. Pinned by five tests — the verified, invalid,
  unverified, empty and unchecked seal states — in
  `tests/unit/test_record_verdict_surfaces.py`.

- **The technical seal's icon matches its state.** Under "No Artifact Hashes to
  Verify" and "Artifact Hashes Not Verified" the seal still drew a green,
  pulsing 🛡️. An empty or unchecked seal now shows a neutral ➖ or ❔ on a muted,
  non-animating seal; the shield stays for a real hash match and the warning sign
  for a mismatch. Pinned by three tests in `tests/unit/test_record_verdict_surfaces.py`.

- **The frozen CLI can run the command groups it lists.**
  `packaging/kokertechdfs.spec` bundled `dfs_headless_cli` through the modules
  static analysis could see, while the root CLI imports its groups lazily through
  `importlib`. A freshly built bundle answered `dfs --version`, `case --help` and
  `actions`, then failed `dfs report generate` with `ModuleNotFoundError: No
  module named 'dfs_headless_cli.report'`. The spec now reads the lazy table from
  `dfs_headless_cli.main` and adds all 20 registered modules as hidden imports,
  so a new command group is bundled without a second list to maintain.

- **A bundle export tells the operator where the zip is.**
  `kokertechdfs.exports.export_case_bundle` promises "the engine's outcome dict
  with an additional `output` key for the GUI" and returned the engine's dict
  untouched, while the engine names the file `bundle_path`. The bundle-export
  banner therefore read `Bundle exported: ` with no path, `set_last_export("")`
  cleared the remembered path instead of setting it, and Open Report stayed
  disabled over a zip that had just been written to `<case>/exports`. The wrapper
  now sets `output` from `bundle_path`, falling back to the path it asked for.
  Pinned by `tests/unit/test_export_bundle_output.py` and
  `tests/gui/test_bundle_export_banner.py`, both failing against the previous
  wrapper.

- **A failed snapshot no longer leaves metadata behind.** The `.meta.json`
  sidecar was written before the archive was copied or encrypted, so a copy that
  failed left a directory listing a snapshot that was never produced — and a
  metadata file describing it. The sidecar is written only once the artifact
  exists, in both the plain and encrypted branches. Pinned by
  `tests/unit/test_forensics_snapshot.py`.

- **The unencrypted snapshot is copied in bounded memory.** The plain branch
  read the whole device tar into memory to write it out, so a gigabytes-sized
  `--full` snapshot peaked at the archive's size and could die after the archive
  had already been built and pulled. The copy now streams the file and removes a
  partial destination when it fails. The encrypted branch still reads the
  archive whole inside `encrypt_file`; that needs streamed AEAD in the native
  extension and is not claimed here. Pinned by `tests/unit/test_forensics_snapshot.py`.

- **The HTTP cache key is written as 32 bytes on Windows.** `_cache_key_path`
  created the key with `os.open(..., os.O_WRONLY | os.O_CREAT | os.O_EXCL)` and
  no `O_BINARY`, so a Windows descriptor translated `0x0a` to `0x0d 0x0a`: a key
  whose 32 random bytes included a newline — about one creation in eight — was
  written as 33 bytes or more. AES-GCM accepts only 16/24/32-byte keys, so every
  cache write on that installation failed and the HTTP cache silently stopped
  caching. The descriptor is binary now, and a key of the wrong length raises
  `HttpError` naming its size and the file to delete instead of failing inside
  the cipher. Pinned by `tests/unit/test_http_cache_memory.py`.

- **A threat-intel exchange is bounded end to end, not per socket operation.**
  `timeout_s` (15–25 s across the call sites, 20 s by default) bounds each
  connect and read, so a server sending one byte just under it kept a lookup
  open for as long as it liked, and the retry/backoff sequence around it
  (four attempts, up to 10 s of backoff each) had no ceiling either.
  `MAX_EXCHANGE_SECONDS` (300 s, 2.3x the worst legitimate sequence) is now
  checked at the top of every attempt and before every chunk read, and the
  refusal names the deadline and the URL instead of surfacing as the generic
  `HTTP GET failed`. The ceiling is a default rather than a law: `http_get`,
  `http_get_json` and `http_post_json` take `deadline_s=` for an exchange on a
  link too slow for 300 s, while zero, negative and non-finite values are refused
  rather than meaning "no deadline". Pinned by `tests/unit/test_core_http.py`.

- **An archive member whose name Win32 would rewrite is refused, not silently
  merged.** `validate_archive_member` strip-normalised the name *before* checking
  for a trailing dot or space, so `assets/x ` passed and the caller was handed
  `assets/x` — a different member's path, which the archive then overwrote. The
  name is now normalised without stripping, so the check sees the component Win32
  opens; device names (`NUL`, `CON.txt`, `nul.txt`, `COM1`–`COM9`,
  `LPT1`–`LPT9`) are refused with the component and the reason named, while
  `evidence.txt` and `v1.2/notes.md` still unpack. Pinned by
  `tests/unit/test_path_safety_phase4.py`.

- **An ADB backup with a flood of members is refused.** The tar branch bounded
  each member's bytes and their total but never counted members, and an empty
  file costs nothing against either budget: a backup of millions of empty
  members filled the volume's inode table instead of failing. `MAX_BACKUP_ENTRIES`
  (1,000,000) is checked before each member is examined, with the refusal naming
  the ceiling and the member, alongside the zip extractor's
  `MAX_EXTRACT_ENTRIES` (100,000). Pinned by
  `tests/unit/test_usb_backup_content_paths.py`.

- **A drip-feeding endpoint cannot grow the threat-intel client's buffer.**
  `_read_capped` fell back to an argument-less `read()` for a response object
  without `read1`, so a body arriving one byte at a time was either read whole or
  raised `TypeError` and reported as the generic `HTTP GET failed`, naming no
  ceiling. A reader with `read(amt)` is now asked for bounded chunks; only a
  reader that takes no amount is read whole, and that result is bounded. Pinned
  by `tests/unit/test_core_http.py`.

### Changed

- **A large result renders one page instead of building a widget per cell.**
  `ResultView.show_result` built a tree item for every key and value, a table
  cell for every field of every record, and a hex dump of the whole payload: a
  50,000-row, 8-column result took 23.6 s and produced 450,002 tree items and a
  71.6-million-character hex view. The grid now renders 500 rows with a
  `showing 500 of 50000 rows — export for all rows` note, the tree and hex panes
  are bounded the same way, and the same fixture finishes in **0.33 s** (334 ms)
  with 4,503 tree items. The full payload is kept: exports still write every row
  and the filter searches every record, so a hit beyond the rendered page is
  found rather than reported missing.

- **`dfs forensics sqlite` checks integrity only when asked.** The default
  analysis ran `PRAGMA integrity_check` and a `COUNT(*)` per table on every
  database, which on a 48.5 MB fixture cost 246.4 ms against **74.9 ms** now.
  `--deep` restores both (255.0 ms on the same fixture, `Integrity check: ok`);
  without it the output says `Integrity check: not run (pass --deep)`, and row
  counts come from `sqlite_stat1` when `ANALYZE` has run, otherwise they read
  `not computed` instead of scanning.

- **A registration batch writes the case manifest once.** `extract all`
  registered each output in its own call, and every call re-read the whole
  manifest and rewrote `case_manifest.json`: 200 outputs meant 200 writes and
  17.5 s on a 2,000-artifact case. `register_case_artifacts` carries the manifest
  through the batch and writes once — **1 write, 4.9 s** for the same 200 files —
  and a batch that raises writes nothing, so a failed run cannot publish a
  half-registered snapshot. Single registrations still write once each.

- **One job, one runtime session, one query.** `CaseStore.get_job` and
  `get_runtime_session` rebuilt every artifact, job and session in the case to
  return one row: 81 ms and 4 statements per call on a 5,000-artifact case, at
  every workflow step and every runtime metadata write. Both now select the row
  by id (**1.9 ms, 1 statement**) and share their column mapping with
  `load_manifest`, so the two read paths cannot drift.

- **The case-record comparison no longer re-serialises the manifest.**
  `case_record_sync_status` wrote the store's manifest to JSON and parsed it back
  to compare it with `case_manifest.json`; it now normalises the dataclasses
  in memory, with the same key spelling and `default=str` behaviour. Zero
  `json.dumps` calls where there were three, and the drift verdict and its
  reasons are unchanged.

- **A report loads the case manifest once, not four times.**
  `build_report_context` loaded the store once itself and again through
  `summarize_case_manifest`, `case_evidence_inventory` and `case_integrity_report`,
  so a 2,000-artifact case was decoded four times before a line rendered.
  Measured on that case: **4 loads, 5,714 ms → 1 load, 4,090 ms (1.40x)**, with
  the report context byte-identical.

- **A bundle export hashes each artifact once.** The export built the integrity
  report — hashing every artifact — and then called
  `generate_case_chain_of_custody`, which hashed them all again: for 100 GB of
  registered evidence, 100 GB read twice before the zip was written. The chain
  now takes the integrity inventory: **6 → 3 `sha256_file` calls, 216 ms →
  109 ms (1.98x)** on three 8 MiB artifacts, and the custody text and integrity
  payload are unchanged.

### Security

- **A device path containing a double quote can no longer break out of the root
  copy, and one helper replaces four copies of the quoting.** `sh_quote` quoted
  for a single shell, and every caller embedded its output in `su -c "…"`, so a
  path such as `evidence/with"quote/$(id)` ended the wrapper: the device's outer
  shell handed `su` a truncated `cp` script and parsed the remainder — `$(id)`
  included — as extra arguments on the evidence device. Each operand is now
  quoted for the shell it lands in and the whole script is quoted for the outer
  one (`dfs/core/shell.py`: `shell_quote`, `su_shell`, `su_argv`,
  `su_cp_command`, `su_copy_command`, `su_remove_command`); passkey export,
  FIDO2, browser extraction, messaging and APK pulls import those instead of
  keeping their own copy. Pinned by `tests/unit/test_sh_quote.py`, which parses
  the built command for that path and asserts only `core/shell.py` defines a
  quote helper.

- **`--token`, `--password` and `--pin` no longer reach the CLI log or the crash
  report.** `cli_start` logged `ctx.params` verbatim, and the unexpected-error
  path put the same dict into the report's `Extra:` line, so a live TAXII token,
  a WiFi password or a pairing/WPS PIN was written to the terminal, to the case's
  `engine.jsonl` and to any report an operator filed. Secret-named options are
  now recorded as `***`, and an option that was *not* supplied stays `None`, so
  "supplied" and "absent" still read differently. Pinned by
  `tests/unit/test_cli_instrumentation.py`.

- **The snapshot key is created owner-only, with no readable window.** The key
  that decrypts an encrypted snapshot was written with `Path.write_bytes`, i.e.
  at the process umask (0644 under 022) beside its own ciphertext, so any local
  account could open the snapshot. It is now created through a descriptor opened
  with mode `0600` (and `O_BINARY`, so a `0x0a` byte in the random key is not
  rewritten as `0x0d 0x0a` into a key AES-GCM refuses); `chmod` remains only to
  narrow a key left by an earlier run. Pinned by
  `tests/unit/test_forensics_snapshot.py`.

### Added

- **The threat-intel commands accept `--deadline SECONDS`.** The exchange ceiling
  added to `dfs/core/http.py` could only be raised by calling the library, so an
  operator pulling a feed over a slow link had no way to say so. `intel cve`,
  `intel cve-risk`, `intel stix`, `intel taxii`,
  `intel ioc-db-sync` and `intel reputation` now forward `--deadline` to
  `correlate_cves_for_apk_package`, `android_cve_risk_score`,
  `load_stix_indicators_from_url`, `load_taxii_indicators` and `sync_ioc_feeds`;
  omitting it keeps the built-in ceiling rather than passing zero, and `0`,
  negative, `inf` and `nan` are refused as a usage error before any exchange
  starts. Pinned by `tests/unit/test_intel_cli_commands.py`,
  `tests/unit/test_intelligence_cve_ioc_vt.py` and `tests/unit/test_ioc_db.py`.

- **A backup larger than the member ceiling can be extracted with an explicit
  one.** The tar extractor refuses more than `MAX_BACKUP_ENTRIES` (1,000,000)
  members, which stops a flood of empty files — but it also refused a genuinely
  larger `/data` backup whole, leaving the operator with no evidence and no way
  to say "this one is fine". `extract_backup(..., max_entries=N)` and
  `dfs exploit usb backup-extract --max-entries N` now pass a larger ceiling;
  omitting it still means the built-in one rather than no limit. The refusal
  lands at the ceiling, so members written before it stay on disk with the
  failure, as the zip extractor already did. Pinned by
  `tests/unit/test_usb_backup_content_paths.py` and
  `tests/unit/test_exploit_cli_wrappers.py`.

- **A tag now produces a verifiable release.** Pushing a `v*` tag runs a
  `release` job that builds the wheel, the sdist and the frozen bundle, writes
  `SHA256SUMS` in `sha256sum` format, re-verifies every hash, and attaches the
  four assets to a GitHub release with `--verify-tag`. `docs/RELEASING.md`
  documents what a release carries, how to verify a download on both platforms,
  the 1 GiB bundle ceiling and what the gates do not cover (no code signing, no
  branch release). The bundle is now built and started by CI too — both specs,
  both `--version`s, and the windowed executable must still be running after ten
  seconds — and the packaging job installs the built wheel into a clean venv and
  runs its console script from outside the checkout.

## [1.2.0] - 2026-10-24

### Added

- **A Git repository.** The tree carried no `.git/` since the 2026-10-16 scan,
  which left every rule that depends on history — commit per task, the
  `[Unreleased]` to version sync, looking at a diff before calling something
  done — documented but unexecutable, and no change attributable or reversible.
  `main` now starts from a baseline commit of the tree as verified on
  2026-10-20 (805 files, 194,536 lines, suite green, footprint 8.6 MiB).
  `.gitignore` and `.gitattributes` were already written for a repository that
  did not exist; build output and local state stay out of it (`dist/`,
  `target/`, `.venv*/`, `.agents/`, `.claude/`, `_xray_scan/`), and the root
  `dfs.exe` — a copy of the PyInstaller CLI whose embedded path is
  `.dist\kokertechdfs\dfs.exe` — is explicitly ignored rather than committed.
  No remote is configured, so nothing has been pushed anywhere.
- CI fails the Python job when total coverage drops below 80% (`--cov-fail-under=80`
  in `.github/workflows/ci.yml`). Coverage had been instrumented but ungated —
  `--cov` with no threshold, and a comment deferring the threshold until a
  baseline existed — while `conductor/workflow.md` and `conductor/tech-stack.md`
  both asked for `>= 80%`. Measured on 2026-10-20: 82% over 32,540 statements
  (branch counting per `pyproject.toml`), identical on CPython 3.12 and 3.14, so
  the gate starts with two points of headroom rather than at a number the suite
  already misses. A fall below it now fails the build and has to be argued in the
  pull request.
- `scripts/check_python_floor.py` — the declared `requires-python = ">=3.12"`
  floor as one command: it creates or reuses `.venv-312/`, installs
  `.[dev,full]` into it, refuses to run on any interpreter other than 3.12, and
  runs `pytest -m "not integration"` offscreen. The four-command recipe it
  replaces failed at `uv pip install -e` with "Cargo metadata failed. Do you have
  cargo in your PATH?" and no hint that uv strips `CARGO` from maturin's
  environment, so every setup failure now ends in the action that fixes it
  (install uv, `uv python install 3.12`, put cargo's directory on PATH, or
  `--recreate` a stale environment). Exit codes separate a broken environment
  (2) from a failing suite (1), and `-- <args>` forwards to pytest for a single
  suspect module. A failed setup step stops the run; the first version ran all
  three preparation steps eagerly and probed an interpreter it had not created.
- `tests/unit/test_check_python_floor.py` — 15 tests pinning each failure
  message, the 3.12-only refusal, the exact pytest invocation
  (`-m "not integration"`, `QT_QPA_PLATFORM=offscreen`), argument forwarding,
  the short-circuit ordering, and strict flag parsing: the command splits
  `--` itself and disables argparse prefix matching, so `--recreat` is a typo
  (exit 2) rather than an implicit request to delete and rebuild the
  environment, or a pytest error reported after the rebuild.
- `dfs_headless_cli/action_capability_catalog.py` and
  `scripts/gen_capability_catalog.py` — one capability table for every surface.
  The per-action maturity claim is written once in the Rust catalogue; this
  generated projection is what the GUI and the registry read, with a `--check`
  guard in CI and equivalence tests. Before it, the registry derived claims for
  `exploit.*` only and the GUI rendered everything else as "implemented-live"
  while the TUI and `docs/MODULES_REFERENCE.md` said "best-effort".
- `case.cancel_job` — engine-level cooperative cancellation (`cancel_case_job`)
  wired to the TUI catalogue and the shared handler. The job model already
  reserved `cancelled` (terminal and resumable) and the reports counted it, but
  nothing could produce it. A late completion or failure now leaves a cancelled
  job cancelled. `case.resume_job` therefore works after the failure operators
  actually hit.
- `dfs/core/logging.set_log_file` — an optional JSONL sink beside the console
  renderer. The GUI anchors it to `<case>/logs/engine.jsonl` when a case is
  activated or restored, so a windowed frozen build (no console) still records
  what the engine decided.
- `case_record_sync_status` — compares `case_manifest.json` with the case store
  and is reported by `case integrity`; `export_case_bundle` refuses to ship a
  bundle whose record disagrees with the store.
- `tests/gui/conftest.py` — a `tracked` fixture that stops and closes widgets in
  reverse order on teardown; the eight duplicated session `qapp` fixtures in GUI
  test modules were removed in favour of the root conftest.
- Result types that can express how they were produced, so callers stop
  inferring it from text: `ProcessResult.timed_out`,
  `OperationRecord.dry_run`, `WpsAttackResult.dry_run`, `JobLogTail` with
  `logs_status`/`logs_error` on job details, `logs_status`/`logs_error` on
  runtime-session details, and `AuthLogRead`
  (`records`/`status`/`error`/`broken_at`).
- `bundle/events.json` in an exported case bundle, carrying the verified case
  event chain, and `event_chain_status`, `event_chain_event_count` and
  `case_record_status` in the integrity report.
- Evidence bookmarks filed from the GUI are registered case artifacts
  (category `evidence-bookmark`), one JSON file per bookmark under the case.

### Changed

- The two quality gates now cover the shipped GUI. `ty` checks `kokertechdfs`
  as well as `dfs` and `dfs_headless_cli` (50 diagnostics, all fixed rather than
  suppressed — including the bridge bug above and
  `ExportFormatDialog.result()`, renamed `selection()` because it overrode
  `QDialog.result() -> int` with a tuple), and coverage no longer omits
  `dfs_headless_cli/interactive.py`. The suite still clears the floor at 81.85%
  with both changes in, so the gate widened without being lowered.
- CI installs from the committed `uv.lock` rather than around it: all three
  `uv sync` steps now pass `--locked`. A stale lock was invisible before —
  measured 2026-10-20 by adding a dependency and leaving the lock alone, where
  plain `uv sync --dry-run` exited 0 (silently re-resolving) while
  `uv sync --locked --dry-run` exited 1 with "the lockfile at `uv.lock` needs to
  be updated". The lock pins 143 packages that a reviewer reads; a green run
  against versions nobody chose was the one outcome CI could not detect, and
  the failure now lands in the sync step instead of in a later test.
- `conductor/workflow.md` no longer tells agents to expect four failures. The
  docs-layout track landed on 2026-10-17, so the full suite is green and the
  "expected red" carve-outs for `tests/gui/test_launch.py` and
  `tests/gui/test_onboarding.py` are gone (52 tests there, exit 0 on
  2026-10-20, whole suite exit 0 on CPython 3.14). Two claims that had gone
  stale in the same file were corrected with it: the documented `-m "not gui"`
  deselect is now reliable because every module in `tests/gui/` carries a
  top-level `pytestmark` (`--collect-only` under that filter selects nothing),
  and the "there is no `CHANGELOG.md` today" instruction was removed now that
  the file exists. `conductor/tool_use_rules.md` rule 4 said the same stale
  thing about the marker and now records the measurement and its closure.
- CI now collects the coverage the repository already configured (`--cov`
  previously appeared nowhere), adds a `windows-latest` job for the primary
  shipping platform, runs the generated capability-catalogue guard, and runs the
  PowerShell surface guard.
- `scripts/Dfs.psm1` completion tables now match the Click CLI: 14 stale entries
  removed or corrected (`disconnect`, `signal`/`whatsapp`/`telegram`,
  `artifact` under forensics, `manifest`/`signing`/`yara` under apk, `integrity`,
  `attach`/`spawn`/`script`, `zero-click`, `address`/`transaction`).
- `scripts/test-completion.ps1` is now a guard: it derives the real surface from
  `dfs <group> --help`, compares it with every hardcoded table, and exits 1 on
  drift instead of printing coloured text.
- `WorkerScheduler.shutdown` escalates its wait once and, if a lane is still
  running, retains the thread instead of letting Qt destroy it — the abort this
  project has already paid for twice.

- `scripts/BluetoothHealthReport.ps1` — read-only host diagnostic that logs radio
  state, bound and driver-store Bluetooth versions, `BTHUSB` events, and USB
  "Device Descriptor Request Failed" ports. Written after a Precision 3520 lost
  Bluetooth to an enumeration fault, where the existing evidence could not
  distinguish a driver problem from a radio Windows never enumerated. Exits
  `0` healthy / `1` degraded / `2` no radio.
- `.github/workflows/ci.yml` — the repository's first CI. Three jobs: Python
  (matrix over 3.12 / 3.13 / 3.14 running `ruff check`, `ruff format --check`,
  `ty check`, `bandit` at high severity, `pip-audit` and `pytest -m "not
  integration"`), Rust (`cargo fmt`, `clippy -D warnings`, `cargo test`,
  `cargo deny`), and packaging (docs guard, generated-reference check, `uv build`).
  Every gate it runs was configured in the repository already and had never
  executed (scan finding F-2).
- `tests/unit/test_packaging_specs.py` — asserts both PyInstaller specs refuse to
  build when the documentation is missing, by executing the guard code extracted
  from each spec.
- `docs/MODULES_REFERENCE.md` — every module and action the product ships,
  generated from the Rust action catalogue (`dfs-tui/src/app/catalog/`). This is
  the document the desktop GUI opens from **Help** and **F1**; that entry
  previously reported "Module reference not found" (scan finding F-1).
- `scripts/gen_modules_reference.py` — the generator for the reference. It
  parses both catalogue styles used in the tree and supports `--check`, which
  exits non-zero when the committed document drifts from the catalogue.
- `tests/unit/test_modules_reference.py` — drift guard proving the committed
  reference is byte-identical to a fresh generation, and that every module and
  action is covered.
- `scripts/gen_fuzz_corpus.py --check` and
  `tests/unit/test_fuzz_corpus_drift.py` — the seed corpus was the last generated
  artifact without the guard the others already had. The generator claimed to
  regenerate the seeds "byte-identically" with nothing asserting it, so a
  hand-edited seed, a renamed target directory or a platform line-ending change
  could have split the corpus from its recorded provenance silently. `--check`
  compares the 28 committed seeds against a fresh in-memory generation and never
  writes; the CI packaging job runs it beside `gen_modules_reference.py --check`
  and `gen_field_specs.py --check`, and the tests also prove the guard is not
  vacuous: a flipped byte, a deleted seed and an extra hand-written seed are each
  reported by name, and a check run leaves the corpus untouched.
- `dfs-core/fuzz/corpus/` — 28 seed inputs (9.4 KB of content, 9,598 bytes) for the native fuzz
  targets, plus `scripts/gen_fuzz_corpus.py`, which records where each seed came
  from and regenerates them byte-identically. The corpus did not exist before: a
  fuzzer with no seeds starts from random noise and rediscovers the file format
  every run (scan finding F-8).
- `dfs-core/src/fuzz_api.rs` — the composition layer the fuzz targets were
  missing: panic-free wrappers around the production parser entry points, with a
  `PyErr` rendered as a string (a rejected input is a fuzz outcome, not a crash)
  and a self-deleting temporary file where the product passes a path. Public but
  deliberately not registered in the `#[pymodule]`, so the Python API is
  unchanged.
- `dfs-core/tests/fuzz_corpus.rs` — 4 tests that replay every committed seed
  through the entry point its target uses and then run a deterministic mutation
  sweep. They run in `cargo test --workspace`, which means an uncompilable target
  or a rotted corpus is caught on a normal pull request instead of by a nightly
  job nobody watches.
- `dfs-core/fuzz/fuzz_targets/ipv4_header.rs` and `pcap_analyze.rs`, and
  `dfs-core/fuzz/README.md` (targets, corpus provenance, how to run).
  `pcap_analyze` is the one that matters most: it drives `pcap.rs`, which is
  almost entirely offset arithmetic over a file that arrived from a device.
- 21 inline tests in `dfs-core/src/pcap.rs`, the only native module with no
  `#[cfg(test)]` block — classic pcap in both byte orders, pcapng, VLAN
  unwrapping, raw-IP and NULL link types, IPv4/IPv6 dispatch, DNS answer
  extraction, and `analyze_pcap_native` end to end including both error paths.
- `.github/workflows/fuzz.yml` — nightly and manual-dispatch fuzzing, one job per
  target, bounded `-max_total_time` (300s default), and the crash inputs plus any
  new coverage-increasing corpus entries uploaded as artifacts.
- `dfs/core/acquisition.py` — a third outcome for acquisition paths: `ok`,
  `empty`, or `failed`. Six paths collapsed *the read failed* into *there is
  nothing there* by swallowing the exception and returning the same empty value
  a device with no such artefact would produce, so the report could not
  distinguish "this device has no lock screen" from "we could not read this
  device" (scan finding F-4). The module also carries `AcquisitionLog` (records
  *and* logs each failure), and `collect_acquisition_failures` /
  `summarize_acquisition`, which walk a report payload so the state reaches the
  case report instead of stopping at the module that produced it.
- `tests/unit/test_acquisition.py`, `tests/unit/test_acquisition_failures.py`,
  `tests/unit/test_report_partial_acquisition.py` — 21 tests: the outcome
  contract, one case per converted site (each simulating the failure that used
  to be swallowed), the partial-versus-complete report rendering, the scoping
  proof for the deliberately best-effort sites, and an assertion that no
  unlabelled `except Exception: pass` remains in the converted modules.
- `dfs/modules/runtime/_bridge/java-bridge-preamble.provenance.txt` — the
  provenance of the vendored, generated frida bridge bundle: content hash, size,
  line count, upstream package, the recipe to rebuild it, and the condition that
  justifies adding the Node toolchain (scan finding F-5). The bundle carried no
  upstream version string and no build script ever shipped beside it, so the
  version is recorded as `unknown` with the reason written down; the hash is
  exact, which is what makes any change to a generated file deliberate.
- `scripts/pin_frida_bridge.py` — verifies the bundle against its pin
  (`--check`, also the default so the archived track's bare invocation keeps
  working) and re-records it after a rebuild (`--write --version X`, which
  **refuses to run without a version**, because an unversioned pin is what let
  this drift). `--check` and `--write` are mutually exclusive. All four other
  generated artifacts already exposed `--check`; this one now shares the shape,
  which is also what CI calls. The tool no longer freezes its paths as default
  arguments: `mismatches()`/`fingerprint()`/`parse_provenance()` resolve `ASSET`
  and `PROVENANCE` at call time, so redirecting them (as the drift test does) is
  honoured instead of silently checking the committed files.
- `tests/unit/test_frida_bridge_provenance.py` — 10 tests: the bundle still
  matches its pin, every required field is present, `unknown` is only acceptable
  with a stated reason, the rebuild procedure and its trigger are written down,
  an unversioned re-pin is refused, the generated file keeps its own CRLF line
  endings, `--check` returns 0 on the committed pin, reports a tampered bundle by
  exit 1, never writes the provenance file, and cannot be combined with
  `--write`.
- `scripts/check_footprint.py` — a documented footprint budget that something
  enforces: 40 MiB for the source tree, 1 MiB per shipped file (one standing
  exception, the generated bridge bundle), and a rule that every local-only path
  stays declared in `.gitignore`. `--check-artifacts` inspects a wheel, sdist or
  directory for local-only content (scan finding F-6).
- `tests/unit/test_footprint_policy.py` — 5 tests covering all three parts of the
  policy plus the artifact check, including that a wheel carrying a `.pdb` is
  reported.
- `CHANGELOG.md`.
- `conductor/` — spec-driven development framework: product, tech stack,
  guidelines, workflow, tool-use rules, and eight scan-derived tracks.
- `AGENTS.md` — agent instructions anchored to `conductor/tool_use_rules.md`.
- The eight completed conductor tracks are archived under `conductor/archive/`.
  `conductor/tracks.md` now lists them with the verification record for each and
  the limitations they carry; two paths that pointed at the old locations (the
  pre-merge backup manifest in this file, and the `pinned-by` field of the frida
  bridge provenance) were repointed, and the provenance pin re-checked.
- Dependencies `pypdf` 6.18.0 → 6.20.1 and `multidict` 6.7.1 → 6.9.1, clearing
  seven published advisories (PYSEC-2026-4154 through -4160 and PYSEC-2026-4244)
  that `pip-audit` reported once it could finally be run. Changed with
  `uv lock --upgrade-package`, which respects the existing declared constraints.
- `[tool.ruff]` now excludes `.agents` and `.scratch`. Both are `.gitignore`d
  local-only trees, neither is project source, and linting them made
  `ruff check .` non-zero for reasons no contributor could fix.
- `USER_MANUAL.md` moved to `docs/USER_MANUAL.md`. The GUI resolves its manual
  from `docs/`, and a second copy at the repository root would be free to drift.
  The two inbound links in `README.md` were updated.
- `packaging/dfs.spec` and `packaging/kokertechdfs.spec` now **fail the build**
  when `docs/USER_MANUAL.md` or `docs/MODULES_REFERENCE.md` is missing, instead
  of silently shipping a bundle whose help surfaces are dead links.
- Every module under `tests/gui/` now carries the `gui` marker. Previously only
  4 of 28 modules were marked, so the documented `-m "not gui"` deselect still
  selected 25 files / 292 tests and silently ran the GUI suite.
- Job and runtime-session log locations are stored relative to the case and
  resolved through `resolve_case_stored_path`. Absolute paths made the record
  machine-specific: moving a case left `case job show` reporting an empty log
  while the file sat in the new directory, and an exported bundle carried the
  exporter's paths, which a receiving machine could read, append to or
  overwrite. A stored path that cannot be placed inside the workspace is
  refused (`tests/unit/test_case_log_paths.py`).
- The integrity report now publishes two verdicts instead of conflating them.
  `custody_chain_status` describes the evidence and is derived from the
  inventory alone; `case_record_status` adds the store's event chain and is the
  value the advisory follows, so a deleted audit row fails the report closed
  without accusing the evidence of tampering (`tests/unit/test_case_event_chain.py`).
- The auth log lives inside the case when one is active
  (`<case>/logs/auth.jsonl`, hash-chained) and stays at the per-user location
  otherwise, so the authorisation trail travels with the bundle
  (`tests/gui/test_auth_log.py`).

### Fixed

- **An interrupted `adb pull` leaves no file for an extraction to read.** adb
  writes into the destination it is handed, so a timeout, an unplug or a killed
  adb left a truncated database or partition image at the artifact path, and
  callers that check `exists()` and a non-zero size cannot tell that from a
  complete acquisition. `AdbClient.pull` and the ADB-TCP extractor's `pull_file`
  now pull to a `.part` beside the destination and rename it into place only
  when adb reports success, deleting the partial on failure; a success with no
  file is an error rather than an empty artifact. Physical extraction counts a
  partition by the pull's result, not by a file sitting at the expected path.
- **`deauth_capture` uses the window it is given.** It slept 5 s, sent the
  deauthentication, slept 10 s and looked at the capture once, so `timeout_s`
  changed the argument and not the wait: a caller asking for 120 s got 15 s and
  the same "Handshake not captured" answer, which named the wrong cause on a
  quiet network. The check now runs every five seconds until the window closes —
  or stops immediately when tshark cannot run — and `dfs exploit wifi
  handshake-capture --timeout` exposes the window for both capture paths, each
  keeping its own default when the option is absent.
- **The exploit audit trail is written into the case.** `AuthorizationManager`
  kept its scopes and `OperationRecord`s in a process-local list, so the only
  durable trace of a high-risk action was the per-command JSON under `derived/` —
  written by the command, not by the authorization that permitted it. A run that
  crashed after acting, or a second process opening the case, had no record of
  who authorized it or what was attempted. Scope creation and every operation
  now also append to the case store's hash-chained event log
  (`exploit.scope_created`, `exploit.operation`), which ships in the bundle as
  `events.json`, and each record carries the `case_event_id` that holds it. A
  live record that cannot be written raises instead of leaving the case silent; a
  dry run logs, because nothing happened that the case has to account for.
- **Reading evidence no longer leaves files beside it.** `mode=ro` protected the
  database's bytes but not its directory: SQLite creates `-wal` and `-shm` beside
  a database whose header declares the WAL format as it opens it, so analysing a
  checkpointed messaging or browser store added two files to `evidence/` every
  time. `dfs/core/sqlite_io.open_evidence_db` now reads a private copy in a
  temporary directory whenever a log or journal has to be consulted — the copy is
  deleted when the connection closes — and uses `immutable=1` only when there is
  nothing left to ignore. Every evidence reader in the extraction, forensics and
  credentials packages opens through it, and the source walk that guards the rule
  rejects a bare `sqlite3.connect` rather than accepting `mode=ro` alone.
- **A captured handshake is recognised from tshark's field output.** Handshake
  verification tested tshark's packet summary for the substring `"handshake"`,
  which tshark never prints — a 4-way handshake's summary reads `Key (Message 1
  of 4)` — so a genuine capture was reported as none and `dfs exploit
  handshake-capture` could not succeed on any machine. The check now asks for
  `wlan_rsna_eapol.keydes.msgnr` and requires messages 2 and 3, the nonce pair an
  offline passphrase test needs, so a capture that joins mid-handshake still
  counts while messages 1 and 2 alone do not. It is pinned by a committed 802.11
  capture, the output real TShark 4.4.19 produces for it, and a test that runs
  tshark when one is installed.
- **`dfs --version` reports the version the package declares.**
  `dfs/branding.py` held literal `APP_VERSION = "1.0.0"` and
  `ENGINE_VERSION = "1.1.0"`, and `version_string()` — what `--version` prints —
  used the first, so a 1.1.0 release announced itself as `v1.0.0`. Neither
  `dfs/core/version.py check_versions()` nor its test looked at that file. Both
  names now derive from `dfs.__version__`, which `version.py sync` maintains.
- **Evidence databases are opened read-only.** `pin.py`, `_keystore_inventory.py`
  and `_passkey_exports.py` opened the pulled database read-write; SQLite's
  journal recovery can then rewrite the export, so it stops matching the hash
  logged for it. All three now open `mode=ro` through `dfs/core/sqlite_io.py`,
  and the passkey reader's read-write *fallback* is gone: a database that will
  not open read-only is a recorded acquisition failure. `immutable=1` is
  deliberately not used — it would make SQLite ignore a `-wal`, which holds
  committed data.
- **An APK unpack writes within a bound.** `safe_extract_zip` validated member
  names but not size, so a crafted APK could fill the volume the case lives on.
  It now refuses a member declaring more than 512 MB and stops at a 4 GB total
  budget, counting as it copies so an understated header is bounded too.
- **A backup is listed only for the device it belongs to.** `list_backups`
  searched the system temp directory and returned every `.ab`/`.tar` there as
  `device_serial`'s backup. It now searches only `./backups` and
  `./backups/<serial>`.
- **SQL identifiers taken from a device database are quoted.**
  `_passkey_exports.py` interpolated table and column names from `sqlite_master`
  between double quotes, so a table named `x" …` escaped them. The quoter now
  lives in `dfs/core/sqlite_io.py` and `sqlite_analyzer` uses the same one.
- **A WPS dry run reports no PIN and no password.** It returned
  `pin="12345678"`, `password="testpassword"`; anything that serialized the
  result without reading `dry_run` recorded a credential no attack recovered.
- **CI actions are pinned to commit SHAs.** Both workflows referenced mutable
  tags (`actions/checkout@v4`, `dtolnay/rust-toolchain@stable`,
  `astral-sh/setup-uv@v5`, …), so a moved tag ran new code in the job that
  builds the shipped wheel.
- **A backup extraction no longer writes evidence files the device never had.**
  `extract_backup(decrypt=True)` did not decrypt anything: it created four fixed
  entries (`apps/com.example.app/base.apk`, `.../data.db`,
  `shared/Pictures/DCIM/photo.jpg`, `shared/Download/file.pdf`) holding the text
  `Simulated content for <path>` and returned them as the extracted files. The
  CLI called it with a hard-coded `decrypt=True`, so an ordinary run of
  `dfs exploit usb backup-extract` on a real `.ab` produced four fabricated
  artifacts in the examiner's output. It now validates the file and raises a
  named `NotImplementedError`; `--raw` extracts the payload after the header
  unmodified, which is the one honest capability the module has.
  `analyze_backup` also stopped reading encryption off bytes 24-25 and parses the
  AB header's four text lines (`is_encrypted`/`app_count` are `None` when the
  header cannot say), and a `.tar` is read with `tarfile` through
  `validate_archive_member`/`ensure_child_path` instead of
  `zipfile.extractall` — the tree's only remaining path-traversal write.
- **An extraction that failed is part of the command's outcome.**
  `dfs_headless_cli/exploit/usb.py` assigned `extract_result` and never read it,
  so a failed extraction printed a green "Backup created successfully", left the
  case JSON holding only the creation result, and recorded the operation as a
  success. The command now prints the extraction error, records the combined
  outcome, and writes the extraction result under `extraction` in
  `backup_extract_<serial>.json`.
- **A simulation is no longer filed as a real, successful operation.**
  `OperationRecord.dry_run` defaulted to `False`, and 24 of the 25
  `record_operation` calls in `dfs_headless_cli/exploit/` never passed it — so a
  dry run of a CRITICAL or HIGH-risk vector wrote `success: true`,
  `dry_run: false` into the audit trail an examiner hands over. The default is
  now `None` ("not stated", which the record and export keep as `null` rather
  than reading as a live run), and every one of the 25 call sites passes
  `dry_run=scope.dry_run`.
- **Zero-click chain and CVE surfaces refuse instead of claiming a compromise.**
  `ChainExecutor._execute_step` fell through to `_simulate_step`, which returned
  `{"dry_run": False, "success": True}` after a 0.1 s sleep, so a live chain went
  `COMPLETED` and its audit record said a CRITICAL operation succeeded. The
  simulation is deleted and a live step raises `NotImplementedError`, which the
  existing required-step path turns into a `FAILED` chain. `_get_device_info`
  returned a hard-coded Pixel 7 on Android 13, so `zeroclick validate` reported
  every target as vulnerable; it now reports `vulnerable: None,
  confidence: "unknown"`, and the live trigger/exploit/post-exploit stages raise
  rather than claiming code execution and two evidence paths.
- **The APK entry ceiling applies to every reader, not one of four.**
  `dfs/modules/apk/_archive_reads.py` is now the single bounded read
  (`read_entry_capped` / `read_entry_prefix`); `secrets.py`, `_code_signals.py`,
  `_decompile_inspection.py` and `_decompile_dex.py` all go through it.
- **A large native library is sampled, not dropped from the APK scan.**
  `_code_signals.py` reads the head of an entry (8 MB) instead of refusing an
  entry over a ceiling, so a 10–30 MB `libmonochrome.so` — the normal size for
  WebView-, Flutter-, Unity- and React-Native-based apps — keeps its
  `native_libraries` entry, its JNI entry points and its URLs. A partial read is
  reported as `truncated_entries` / `truncated_entry_count`, and each native
  library now carries `size_bytes` (what the file is) alongside `scanned_bytes`
  (how much of it was read).
- **A GATT operation's audit record carries its result.**
  `dfs exploit bluetooth gatt` recorded `success: true` unconditionally, because
  the result was local to the coroutine: a read with no BLE client printed
  "Read failed" and then filed a successful operation, and a failed connection
  was filed the same way. The outcome is now captured from the operation and
  recorded with its error.
- **The wallet artifact is read once, and the passkey store is copied by
  streaming.** `wallet.py` read the same file twice with `read_bytes()` and no
  ceiling; one `_read_text_capped` now reads it once at a 256 MB bound and
  returns the reason when it cannot. `fido2.py` copied a credential database with
  `write_bytes(read_bytes())` and now uses `shutil.copyfile`. A dry run of the
  TCP extractor no longer reports 100 files and 10 MB, a simulated BLE read or
  write reports `success=False` instead of returning four invented bytes, and the
  unused `custody.save_log` is gone.
- **One arrow press moves one row in the TUI.** crossterm's Windows event source
  reports both halves of every keystroke — a `Press` and, when the key comes back
  up, a `Release` — and the dispatcher fed both into the same keymap, so every
  binding ran twice on Windows only, and a single ↓/↑ press skipped a row (in the
  Core menu, Doctor → Health, never Features). `event::handle_event` now drops
  `KeyEventKind::Release` before dispatch, so only the key-down edge drives the
  UI; terminals that never report a `kind` (Unix without the kitty protocol) send
  `Press` for every event and are unaffected. Pinned by
  `dfs-tui/src/event/tests/navigation.rs` — `key_release_events_never_move_the_selection`
  and `action_menu_steps_one_action_per_press` fail on the old dispatcher (a
  release alone moved the module selection, and one press plus its release
  landed two actions down). Verified in a real Windows console by driving the
  rebuilt `dfs.exe` with injected key records: one Enter opens Core on
  `› Doctor`, one press moves to `› Features`, a second to `› Health`, and one
  ↑ press returns to `› Features`.
- An artifact whose recorded path lies outside the case is no longer reported as
  `verified`. Registration accepts an outside path and stores it absolute
  (`dfs/core/_case_artifacts.py:358`), so such a case verified on the machine that
  wrote it — and a re-hash read whatever sat at that path afterwards — while the
  bundle a recipient receives pointed at a disk they do not have
  (`SCAN_REPORT_Dfs_20261021.md`, F-10). The evidence inventory now reports those
  rows as `external`, never hashes them, counts them as `external_count`, and the
  custody and record verdicts fall to `unverified`. The advisory names the bundle
  problem ("stored outside the case workspace") rather than blaming the audit trail,
  and the text report prints the count. Pinned by
  `tests/unit/test_external_artifact_verification.py`, which now manufactures a
  legacy manifest entry directly because registration refuses that path.
- **An artifact is part of the case bundle or it is not an artifact.**
  `register_case_artifact` / `register_case_artifact_with_status` now raise
  `ArtifactOutsideCaseError` (`DF-8003`, also a `ValueError`) naming the artifact
  path and the case root, before the bytes are hashed and before anything is
  written, instead of storing the outside path absolute (scan F-10, second half).
  `dfs case register` therefore exits 1 with both paths in the message and leaves
  the manifest untouched. Report outputs keep working: `report generate`,
  `report compare`, `report chain-of-custody` and `report integrity` still write
  wherever the caller asks, but an output outside the case prints
  "written but not registered as an artifact" (TUI reports say the same in their
  result message) rather than entering the manifest as if the bundle carried it.
  Measured before the guard landed: of 224 artifact registrations across
  `tests/unit` and `tests/modules`, 6 came from outside the case root, all of them
  report outputs in four tests; `tests/gui` had none. Pinned by
  `tests/unit/test_artifact_registration_scope.py`.
- A runtime session's event log now shows what was written. A line that failed
  `json.loads` was replaced with `event_type: "raw"` stamped `_utc_now()`, so a
  corrupted or half-written row sorted to the end of the timeline looking like an
  event that had just occurred, and the status travelling beside the events was a
  `path.exists()` check that answered `ok` for a file it never opened — the reader
  then returned no events, so "unreadable" read as "nothing logged"
  (`SCAN_REPORT_Dfs_20261021.md`, F-7). An unparseable line is now
  `event_type: "unparsed"` with `timestamp_utc: None`, its 1-based line number,
  the original text and the decode error, and a log path that exists but cannot be
  opened reports `unreadable` with the `OSError`. Pinned by
  `tests/unit/test_runtime_event_reader.py`.
- **The case's audit-trail verdict no longer blocks the interface.**
  `MainWindow` read and re-hashed the whole authorisation trail on the event-loop
  thread every time the case changed or the grid refreshed: measured 106.0 ms for
  a 5,000-record trail (174.9 ms on construction), growing linearly with the
  trail — the limitation recorded by
  `the_record_verdict_must_reach_every_surface_20261021`. The read now runs on a
  worker thread (`kokertechdfs/ui/record_verifier.py`), which puts its answer on
  a queue that a 25 ms timer drains on the event-loop thread — the shape
  `DevicePoller` already uses, since emitting a Qt signal from a raw thread
  crashed the interpreter under Python 3.12. The status bar shows
  `record checking…` while the read is in flight, and an answer about the case
  the operator just left is discarded (request generation **and** a case-root
  comparison), so a slow read for case A cannot paint over case B's verdict.
  Re-measured on the same 5,000-record case: construction 49.0 ms, switching out
  and back 1.4 ms with the label reading `record checking…`, verdict applied
  203.6 ms later off the UI thread. Pinned by
  `tests/gui/test_case_record_surface.py` (9 tests), whose off-thread and
  non-blocking tests fail against the inline read (`the switch blocked for
  401 ms`) and whose stale-verdict test fails when both guards are removed.
- The verdict beside a runtime event log is no longer a probe that reads one
  byte. That probe answered `ok` for a log that opened and then failed partway
  through, so the details view reported "read" while returning fewer events, and
  a log that was not valid UTF-8 raised `UnicodeDecodeError` out of the reader
  entirely under an `ok` status (the residual case recorded by
  `the_audit_trail_shows_what_was_written_20261021`). `_read_runtime_session_log`
  now performs the one real read and returns the verdict and the lines together:
  `unreadable` covers an `OSError` and a decode failure, the events and tail are
  paginated from those same lines, and a details request reads the log once
  instead of twice plus a probe — so the verdict and the events can no longer
  disagree about one file. Measured end to end through
  `case_runtime_session_details`: a healthy three-event session reports
  `ok`/3, the same log with invalid bytes appended reports `unreadable` with the
  decode error, 0 events and an empty tail, and no exception escapes. Pinned by
  three new tests in `tests/unit/test_runtime_event_reader.py`, all of which fail
  against `HEAD`.
- The APK secret scan no longer decompresses an entry of any size. It bounded how
  many entries it read (`max_files=500`) and nothing about how large one was:
  `z.read(name)` expanded whatever the archive declared
  (`dfs/modules/apk/secrets.py:239`), so one deflated entry that expands to
  gigabytes — the classic zip-bomb shape, in a file that is untrusted by
  definition — sized the scan's allocation (`SCAN_REPORT_Dfs_20261021.md`, F-3).
  A single `MAX_ENTRY_BYTES` ceiling (8 MiB) now refuses an entry from its declared
  size, the read itself is bounded so a lying central directory cannot unbounded
  the allocation, and a skipped entry is recorded as a failed acquisition naming
  the entry and the ceiling — "not scanned" is not "no secrets". Pinned by
  `tests/unit/test_apk_secrets_bytes.py`, whose 9 MiB fixture the previous code
  scanned and matched.
- Text-mined DNS no longer invents hostnames, borrows an answer from elsewhere in
  the text, or hides its record cap. `extract_dns_records` applied the first
  `answer=` found anywhere in a text to every `qname=` in it, accepted
  `config.json` and `libfoo.so` as domains through an unanchored sweep, returned
  `out[:150]` with no signal, and let the caller's `query_count` report the cap as
  the total (`SCAN_REPORT_Dfs_20261021.md`, F-4 and F-6) — fabricated and
  withheld evidence in the section a reader treats as observed traffic. Answers
  are now attributed only to a query on the same line, the sweep accepts a dotted
  token only when its last label is a plausible top-level label, a hint match is
  not emitted twice, and `extract_dns_records_with_status` carries `truncated` and
  `dropped_count` into `summarize_dns_records`, where `query_count` counts what was
  observed and `returned_count` what was kept. Pinned by
  `tests/unit/test_dns_text_mining.py`.
- The case-record verdict now reaches every surface that reports a case's
  integrity, and the verdict no longer says `verified` where nothing was verified.
  `case_record_status` — the verdict that folds the store's event chain into the
  artifact verdict — was computed at `dfs/core/_case_reporting.py:323` and read by
  nothing outside the tests, so a case whose audit trail had been tampered with
  rendered a green "Chain of custody: verified" badge beside no mention of the
  broken record (`SCAN_REPORT_Dfs_20261021.md`, F-2). The HTML evidence chain now
  carries a second "Case record" badge, the comparison table has a
  `case_record_status` row, the text report names it, and the GUI status bar shows
  `record ok` / `record failed at #N` for the active case — the reader existed,
  nothing displayed it (F-11). Two overstatements are gone with it: an inventory
  with no artifacts reports `empty` with "nothing to verify" instead of `verified`
  (F-9), and the export adapter no longer substitutes `{"status": "verified"}` for
  a missing verification block (F-5). `dfs report integrity --check` reports the
  verdict and exits 0 (verified), 1 (anything not verified) or 2 (tampered or
  unreadable), writing and registering nothing, so the command can gate a pipeline
  instead of only describing one (F-8).
- A pull that fails no longer leaves a copy of the passkey store on the examined
  device. `pull_passkey_artifacts` staged each credential database on
  `/sdcard/dfs-<name>` and removed it inside the pull's `try` block
  (`dfs/modules/credentials/fido2.py:113`), so a raising `adb pull` jumped to the
  `except` and skipped the removal — leaving a `Web Data` or fido database on the
  device's world-readable `/sdcard` while the case recorded only "pull failed"
  (`SCAN_REPORT_Dfs_20261021.md`, F-1). The removal now runs in a `finally`, and a
  removal that itself fails is recorded on the artifact as a failed acquisition
  naming the remote path, so a bundle can state that a copy may remain. Pinned by
  `tests/unit/test_credentials_fido2.py`, whose two new tests fail against the
  previous code.
- A capture above the raw-text scan limit now says so. `analyze_pcap` reports
  `text_scan: "scanned"` or `"skipped"`, and the summary and API discovery carry
  it. For a format both packet readers decode the skip is harmless (measured on
  a 64.7 MiB capture: same four endpoints as a 25.9 MiB one, 17 s and 259 MB
  saved); for a link type neither decodes it was the only text source, and a
  65.6 MiB `LINKTYPE_USER0` capture returned `status: "ok"` with no endpoints
  and no indication why. The discovery's review notes now say the raw text was
  not scanned when that is the case (`Dfs_DIFFERENTIAL_REVIEW_2026-10-21.md`,
  D-5). Pinned by `tests/unit/test_capture_memory_limits.py`.
- Reading a case no longer creates the store it reads, and a missing audit trail
  is no longer reported as verified. `load_case_manifest` and the integrity
  report both went through `CaseStore.open`, which creates
  `case_store.sqlite3` and migrates `case_manifest.json` into it — so deleting
  the audit trail and asking for an integrity report produced a fresh chain, one
  `case.migrated` event and `event_chain_status: verified`
  (`Dfs_DIFFERENTIAL_REVIEW_2026-10-21.md`, D-1). `load_case_manifest` now
  answers from `case_manifest.json` when no store file exists (that file is
  written on every manifest save), `CaseStore.read_events` reads the store
  read-only without creating it, and `verify_event_chain([])` returns
  `unavailable` rather than `verified`. A deleted or empty trail reports
  `case_record_status: unverified` with an advisory that says the trail is
  unavailable. Pinned by `tests/unit/test_case_event_chain.py` and
  `tests/unit/test_case_store.py`, written failing first.
- A corrupt `case_store.sqlite3` is a verdict, not a traceback (same review,
  D-2). The integrity report raised `sqlite3.DatabaseError: file is not a
  database`, and `export_case_bundle` failed with it before writing the zip. The
  store read now maps a corrupt file to `event_chain_status: invalid` (a locked
  or unreadable store to `unavailable`) with the audit-trail advisory, and the
  bundle ships with `event_chain_status: invalid` and no event rows, so a
  damaged case can still leave the machine.
- The authorization log verifies every record that carries a hash even when an
  earlier record predates the chain. The reader set a file-wide `legacy` flag on
  the first record without `entry_hash` and then skipped verification for every
  later record, so one prepended line turned a detected edit into
  `status: legacy` with no `broken_at` (same review, D-3). A mixed file is still
  labelled `legacy`, but a tampered chained record now fails at its index.
- A USB lock-bypass simulation no longer claims access. `LockBypass.bypass(...,
  dry_run=True)` returned `AccessLevel.SHELL`, and `to_exploit_result` set
  `shell_access` from `success`, so a dry run read as a live compromise in any
  consumer that did not consult metadata (same review, D-4). The simulation now
  reports `AccessLevel.NONE`, and `shell_access`/`root_access` derive from the
  access level instead of from success.
- The custody verdict now describes the evidence instead of the log it was
  built from. `case_integrity_report` derived `custody_chain_status` by
  re-verifying a chain it had just hashed, so a replaced artifact reported
  `modified_count=1` beside `custody_chain_status=verified` — a forensic report
  printing "Chain of custody: verified" over evidence that had drifted
  (`SCAN_REPORT_Dfs_20261020.md`, F-1). The verdict now follows the inventory,
  which re-hashes what is on disk: `modified`/`unreadable` ⇒ `invalid`,
  `missing` ⇒ `unverified`, otherwise `verified`. The entry-hash verdict is kept
  under `summary.custody_entry_chain_status`, and the report's custody badge
  reads the derived value rather than the entry chain. Pinned by
  `tests/unit/test_case_integrity_custody.py` (4 tests, written failing first).
- `check_footprint.py --check-artifacts` fails closed instead of passing over
  zero inputs. A missing or empty path used to print "Artifacts inspected: []"
  and exit 0, so renaming or emptying `dist/` turned the symbol-file gate green
  (same scan, F-13). `artifact_violations()` keeps its contract that an absent
  path yields no violations; the command now reports `inspected 0 artifacts` on
  stderr and exits 2, and does so whether or not `--check` is passed, because
  the case is a broken invocation rather than a footprint finding. `ci.yml`
  additionally runs the check in the Windows job, the only
  job that builds a Windows wheel and therefore the only one where a `.pdb` can
  appear (F-14). The same gate no longer counts `.coverage`, its parallel-mode
  shards or `coverage.xml` as shipped source: a 2 MiB coverage database used to
  trip the 1 MiB per-file rule and turn the footprint check red after any
  `pytest --cov` run, which is a red about the last command rather than about
  the tree.
- The coverage floor and the type gate now cover what ships. `pyproject.toml`
  omits only `dfs/__main__.py` from coverage instead of also omitting
  `dfs_headless_cli/interactive.py` (the 368-line menu that wires the wallet,
  credential and extraction actions), and `[tool.ty.src].include` now names
  `kokertechdfs` alongside `dfs` and `dfs_headless_cli` — 57 GUI files, the
  primary shipped surface, previously outside both gates (same scan, F-15).
  Coverage total is 81.85% against the 80% floor, with `interactive.py` measured
  at 15% rather than ignored. `ty` then raised 50 diagnostics in the GUI, all
  fixed rather than suppressed, and the test suite was green throughout.
- The report's content hash now covers the report's conclusions, not just the
  inputs to them (`SCAN_REPORT_Dfs_20261020.md`, F-2). Only the case id,
  artifacts, inventory and integrity summary were hashed, so sections, timeline,
  job outcomes and recommendations could be rewritten while the published
  fingerprint still matched the report. Sections, highlights, the collection
  timeline, recommendations and the job/runtime outcomes are in the digest now,
  with renderer-added anchors and display fields stripped so presentation does
  not move it. Two reports differing only in their sections hash differently and
  a re-render reproduces its digest; pinned in `tests/unit/test_reporting_html.py`.
- There is one definition of a file's SHA-256 again. Four copies existed with
  two signatures, and the custody log's copy answered `"unreadable"` for a file
  it could not read — a digest that string-compares equal for every unreadable
  file, in the record a forensic report is judged by (F-3). `dfs/core/hashing.py`
  now holds `sha256_file()`, which returns `(digest, size)` and raises `OSError`;
  `dfs/core/custody.py`, the case recorders, `chain_of_custody.py` and
  `booster.py` all use it. `log_pull` and `log_push` now raise on an unreadable
  local file instead of recording a placeholder hash, and
  `verify_artifact_seal` reports that as `CustodyTamperError`.
- The APK secret scanner no longer reports a capped scan as a clean one. It
  stops at 500 candidate entries by default and used to break out of the loop
  without telling anyone, then derived its status from whether it had found a
  match — so an APK whose only secret sat in entry 501 scanned as
  `empty 0 0`, the same answer as an APK with no secrets at all
  (`SCAN_REPORT_Dfs_20261020.md`, F-5). The boundary now records a
  `SecretScanTruncated` entry through the `AcquisitionLog` the function already
  held, naming the cap and the first unscanned entry, so the result is `failed`
  with one recorded error. The cap still stops the walk, a complete scan without
  a match is still `empty`, and a secret inside the cap is still reported.
- `analyze_pcap` now says whether it parsed the capture. A file that is not a
  capture and a capture with no packets both came back as the same payload:
  both parse routes logged their exception and fell through to
  `total_packets: None` with no status key (F-6). It now returns `status`
  (`ok`/`empty`/`failed`) and `error` beside the existing keys, and
  `summarize_pcap` / `extract_api_endpoints_from_pcap` carry both into the
  stored analysis, which the report turns into an acquisition failure. The
  report's acquisition summary now also walks the traffic and APK analyses it
  renders: without that it printed `complete` for a case whose registered
  `network-analysis` artifact said `failed`, so the section and the summary
  disagreed. A failed capture now marks the report as partial, names the file in
  the acquisition section, and raises the "Acquisition is incomplete" highlight.
  `summarize_pcap` also parses each capture once instead of twice.
- An integrity report no longer reads the whole case twice. It built the
  evidence inventory for the verdict, then the chain-of-custody items rebuilt
  the same inventory, so every artifact was hashed twice per report; an
  N-artifact case cost 2N full reads. Measured on a 128 MiB artifact the report
  took 0.777 s, 0.396 s of it the duplicate; `case_chain_of_custody_items` now
  takes the inventory its caller already has.
- `make_app_context(config_path=...)` built a bare `DfsConfig` where a
  `LoadedConfig` was expected and then read `.config` from it, so a custom
  config path could never work; found when `ty` was pointed at `kokertechdfs`.
- `ExportFormatDialog.result()` returned a `(format, destination)` tuple while
  overriding `QDialog.result() -> int`, so any caller reading the base-class
  contract got a tuple. Renamed to `selection()`, with the two callers and the
  tests updated — also found by pointing `ty` at the GUI.
- The Linux CI job installs the Qt runtime libraries PySide6 needs.
  `QT_QPA_PLATFORM=offscreen` does not make Qt self-contained: the offscreen
  platform plugin still links `libQt6Gui`, and the PySide6 wheel bundles Qt but
  not Qt's system dependencies. Measured from the exact wheel CI installs
  (`pyside6-essentials` 6.11.2, `manylinux_2_34`), the DT_NEEDED entries of
  `libQt6Gui`/`libQt6Widgets`/`libqoffscreen` name 20 external SONAMEs —
  `libEGL.so.1`, `libGL.so.1`, `libX11.so.6`, `libfontconfig.so.1`,
  `libfreetype.so.6`, `libglib-2.0.so.0`, `libxkbcommon.so.0`,
  `libdbus-1.so.3`, `libzstd.so.1`, `libbrotlidec.so.1` and
  `libgssapi_krb5.so.2` among them. If any one of them is absent,
  `import PySide6.QtWidgets` fails at collection and takes the whole job with
  it before a single GUI test runs. The runner image's published manifest lists
  tools, not system libraries, so whether ubuntu-latest already carried them was
  not verifiable from a Windows host — the step installs them unconditionally
  instead of trusting it, and the package names were checked against the noble
  archive index, where `libglib2.0-0` does not exist and `libglib2.0-0t64` is
  the real name.
- `DevicePoller` no longer emits a Qt signal from its raw worker thread. The
  worker puts its result on a plain `queue.Queue` and a 25 ms `QTimer` drains it
  on the event-loop thread, so a completed query can no longer reach
  `qapp.processEvents()` from a thread the previous test left behind. That race
  is what killed the first 3.12 gate run with a Windows access violation inside
  `tests/gui/test_device_panel.py`. `stop()` also stops the drain timer and
  discards queued results. Verified under Python 3.12: the panel module passed
  ten consecutive runs and the whole tree is green (1702 passed, 8 skipped).
- Report metric sub-labels now reach the rendered report: `_METRIC_SUB_LABELS`
  is exposed to Jinja and the executive template reads it. The module had two
  `_metric_sub_label` definitions (the first shadowed) and a test for a helper
  no template could reach.
- `AGENTS.md` no longer claims four GUI tests are known-red (the docs layout
  landed and the suite is green), and `conductor/product.md` reports the current
  test count and that all eight scan tracks are archived.

- `cryptography` is a declared dependency now. `dfs/modules/reporting/chain_of_custody.py`
  imports it unconditionally, but it was never in `[project] dependencies` — it
  only arrived transitively through the `apk`/`pdf` extras (`androguard`,
  `pyHanko`, `pyhanko-certvalidator`), so any clean environment failed to import
  `dfs.core.case` and therefore the whole CLI. The first 3.12 matrix leg caught it
  as 25 collection errors; `cryptography>=42` is now declared and the lock updated.
- A diagnostic `QThread` could be destroyed while it was still running, which
  aborts the interpreter outright. `AdbSetupDialog` re-runs diagnostics from four
  paths (the button, plus the `finally` blocks of connect, restart and pair), and
  each rebound `self._diag_worker` — dropping the last reference to the previous
  pass, so Qt destroyed a live thread. A single-process `pytest tests/gui` died
  for this reason in the *next* file (exit 127) after all 16
  `test_adb_setup_dialog.py` tests had passed. `stop_diagnostic_worker()` now
  interrupts, joins, and — when the thread will not stop inside the timeout —
  retains the worker until it finishes, so no dialog can lose a live thread; a
  superseded pass is also disconnected from the results handler. `pytest
  tests/gui` now completes in one process: **350 passed**.
- The GUI Help / F1 module reference and the onboarding "Open the complete user
  manual" link now resolve to real files. This turns the suite green: the four
  failures (`tests/gui/test_launch.py`, `tests/gui/test_onboarding.py`) were all
  caused by the missing `docs/` directory (scan finding F-1).
- The onboarding quickstart no longer deletes the user-manual link when the open
  fails. A failed open now reports the reason in an accessible status line and
  **keeps the link**, so the operator can retry it. Previously the error handler
  blanked the body, removing the one control that would have let them try again
  (scan finding F-9).
- `tests/unit/test_property_bruteforce.py::test_dictionary_attack_not_in_wordlist`
  was flaky by construction: it draws a password from `[a-z0-9]{1,8}` and then
  writes a wordlist containing `other`, `password` and `123456`, so the draw could
  coincide with an entry and the "not in wordlist" assertion would fail. The
  intended precondition is now stated explicitly with `hypothesis.assume`, so
  those draws are rejected instead of asserted on.

- The 100.8 MiB pre-merge archive that shipped inside the product is gone from
  the working tree (scan finding F-6).
  `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` held **two complete
  predecessor source trees and two nested git repositories**
  (`Dfs-main/.git/`, `KokertechDFS/.git/`) — and this working tree has no `.git/`
  of its own, so it also held the only version history present on disk. Its
  contents were recorded first, in
  `conductor/archive/slim_the_delivered_footprint_20261016/pre-merge-backup-manifest.txt`
  (3,636 entries, both trees, both nested repositories, size and sha256), because
  it was the one irreversible action in the scan's track set; removal was then
  made on **explicit user instruction, after being told plainly that it could not
  be undone and that relocating it outside the project was available instead.**
  The user chose deletion. `.scratch` went from 101 MiB to 44K; the one real source
  file in that directory, `.scratch/gen_field_specs.py`, was left untouched, and
  `.gitignore` still declares the path local-only so a fresh checkout does not
  re-add it.
- The delivered footprint is now measured and budgeted instead of assumed
  (scan finding F-6). Measured before-state: `target/` 8,207 MiB, `.venv/` 1,040
  MiB, `dist/` 346 MiB, `build/` 134 MiB, `.scratch/` 101 MiB, `.rustbin/` 37 MiB
  — and the actual content question, isolated from regenerable build output:
  `dfs/dfs_core.pdb` **390.3 MiB**, a **100.8 MiB** pre-merge backup archive, and
  `dfs/dfs_core.pyd` 26.2 MiB. The source that ships is **8.2 MiB in 822 files**
  before this track's own additions and **8.5 MiB in 827 files** after them (the
  five new files being the two check tools, their two test modules and the
  recorded archive manifest), re-measured during verification at **8.3 MiB in 798
  files** on a clean tree once this session's own test-run XML scratch was moved
  out of the working directory; the "15× larger tree" was build output and a
  backup all along.
- `[tool.maturin]` now excludes the linker's symbol files and the caches, so a
  wheel or sdist cannot pick them up through `python-packages = ["dfs", ...]`.
  The delivered PyInstaller bundle was measured and carries no `.pdb` and nothing
  above 100 MB, which is the evidence behind keeping the 390.3 MiB
  `dfs/dfs_core.pdb` locally rather than deleting it or putting it in LFS: it is a
  debug artefact for native crash analysis, it is regenerable from a build, and it
  was never on the release path to begin with.
- `.github/workflows/ci.yml` — the packaging job now runs the footprint budget,
  an artifact check (`--check-artifacts dist/`) and the frida bridge provenance
  check after `uv build`.
- `dfs/modules/runtime/frida_manager.py` — its docstring now points at the
  provenance file beside the generated bundle rather than describing provenance
  in prose that a rebuild would not carry.
- Acquisition failures are no longer reported as absences (scan finding F-4,
  the highest-impact substantive finding in the scan). Each converted result now
  carries `status` and `acquisition_errors`, and neither field has a default, so
  a new caller must state what happened rather than inherit a silent `ok`:

  * `dfs/modules/credentials/pin.py` — the `locksettings.db` pull/`SELECT` and
    the `su` probe. The consequence was the worst of the six: the recommendation
    was derived from flags that had defaulted to `False`, so an unreadable device
    produced "Lockscreen is disabled or unsecured. Device storage can be
    imaged/analyzed directly." It now ends with `INCOMPLETE: 1 source unreadable
    (/data/system/locksettings.db)…` and tells the operator to re-run with root.
  * `dfs/modules/crypto_wallet/wallet.py` — an unreadable file (was
    `text = ""`, indistinguishable from an empty file) and a JSON-shaped
    keystore that fails to parse. Plain text landing in the same `except` is
    *by design* (it is the signal to fall through to the regex scan) and is not
    recorded as a failure.
  * `dfs/modules/apk/secrets.py` — a scan that could not open the archive, and
    an archive entry that could not be read, were both reported as an APK with no
    hardcoded secrets. `scan_archive_with_status` returns a `SecretScanResult`
    and the APK report consumes it; `scan_archive_for_secrets` remains as a thin,
    documented-lossy wrapper.
  * `dfs/modules/credentials/_passkey_exports.py` — the header read, the open,
    each table that could not be inspected, and the parse itself. The
    `conn.close()` inside `finally` is *not* converted: closing a read-only
    handle cannot lose records, so it is labelled best-effort instead.
  * `PasskeyArtifact` now stamps each pulled artifact with its own state,
    including the branch where the pull failed — an artifact with no records
    because we never got the file is no longer identical to one with none.

  The case report renders the state: an "Acquisition completeness" section, a
  first-in-list highlight (`Acquisition is incomplete: partial: N source(s)
  unreadable`), and a report-preview note, all of which the technical and
  executive templates already display.
- The three `cargo-fuzz` targets in `dfs-core/fuzz/fuzz_targets/` could not
  compile, so the fuzzing capability had never run — not because nobody ran it,
  but because it could not be built (scan finding F-8). Each target called a
  parser entry point directly, but every one of those is a `#[pyfunction]` taking
  `Python<'_>` as its first argument and living in a module private to the crate,
  and `sqlite_table.rs` had an empty body because the SQLite parser takes a file
  path rather than bytes. The targets now call `dfs_core::fuzz_api` and do real
  work.
- The corpus is 28 seeds named `*.bin`: `.gitignore` excludes `*.db`, `*.sqlite`,
  `*.dex`, `*.apk`, `*.pcap` and `*.pcapng` repository-wide, so a seed named
  after its container would be missing from a fresh clone, and the fuzz-local
  `.gitignore` ignored `corpus/` outright.
- The `rate_limit_per_device` and `rate_limit_global` config keys now throttle
  ADB operations. `dfs/core/rate_limiter.py` was implemented, unit-tested,
  config-exposed and advertised in the user manual ("Concurrency throttling to
  protect ADB daemon stability") but no production code ever called it: an
  operator who set `rate_limit_per_device = 1` got no throttling and no warning
  (scan finding F-3).

  An intent check across all 511 `.py` files in the pre-merge backup tarball
  (both predecessor trees, since deleted — see **Fixed**) found the module imported only by its own test and
  the config keys referenced only by their own declarations — unfinished wiring,
  not a deliberate removal, so the fix is to wire it rather than delete the
  module and retract the manual. A throttle that is claimed but absent is worse
  than one that is absent and documented as such.

  `AdbClient` acquires through `_RateLimitedMixin`: the gate and the per-device
  key derivation sit in a single place, so no later client can bypass them. The
  key is the `-s <serial>` value the call sites already pass; calls with no
  target share one bucket rather than escaping the limiter.

  A refused acquire raises the new typed `RateLimitExceeded` (naming the limit
  and how to raise it) instead of proceeding. This is deliberately loud: an
  operation that never ran must not be indistinguishable from one that did, and
  silently proceeding is what made the missing wiring invisible in the first
  place. The limiter stays optional (`None` by default), so constructing an
  `AdbClient` directly is unchanged.
- `tests/unit/test_adb_rate_limit.py` — acquire is called on `run()`; the
  per-device key comes from `-s`; two serials do not share a bucket; a throttled
  call raises rather than returning a result; and no limiter means the previous
  behaviour.

- A whole-repository audit on 2026-10-20/21 fixed the findings below, each
  pinned by a test that fails on the old behaviour:
  - `dfs exploit auto` now passes the same authorization gate as every vector
    command. It called neither `validate_operation` nor `record_operation`, so
    without `--lab-mode` it ran live ADB-TCP, Bluetooth, WiFi and lock-bypass
    attempts against an arbitrary target and left no audit record. Refusals
    name the reason; a lab-mode run appends an operation record
    (`tests/unit/test_exploit_auto_authorization.py`).
  - Every `adb` invocation in the USB lock-bypass paths inspects its exit
    status, including the `settings put` pairs. A declined on-device
    confirmation, an offline device or a rejected setting used to return
    `success=True` with shell access without reading the result at all
    (`tests/unit/test_usb_lock_bypass_paths.py`).
  - A simulated WPS attack no longer converts to a live access level. The dry
    run still returns its fabricated PIN and password, but
    `to_exploit_result` reports `AccessLevel.NONE` and keeps `dry_run` in the
    result and the audit record (`tests/unit/test_wps_dry_run.py`).
  - An uncatalogued `exploit.*` action is no longer advertised as
    `implemented-live`; the capability claim now comes from the catalogue, with
    the conservative status otherwise. `exploit.scan.zeroclick` keeps
    `poc-only` instead of being demoted by the `exploit.scan.` prefix
    (`tests/unit/test_capability_catalogue_defaults.py`).
  - A job or runtime-session log the case cannot read reports no lines **plus**
    an error, instead of a fabricated `{"level": "error"}` row inside
    `logs_tail`/`events_tail` that an operator could not tell from an entry the
    job wrote. `limit=0` returns zero lines rather than every line
    (`tests/unit/test_case_log_paths.py`).
  - Flagging evidence in the GUI files a registered case artifact. The flag
    used to paint "⭐ Evidence Bookmarked to Case" while the handler ignored the
    payload, so the operator was told twice that a finding was filed and the
    case did not contain it; with no active case the message now says the
    bookmark was not filed (`tests/gui/test_evidence_bookmark.py`).
  - The case-switch dialog no longer offers **Save** and then discards anyway:
    it offers Discard and Cancel and states that open module windows will be
    closed and their results discarded (`tests/gui/test_case_switch_dialog.py`).
  - A completed result that returned no rows renders as completed-empty instead
    of "Run an action to see results here." under a green banner
    (`tests/gui/test_result_view_payloads.py`).
  - `case.chain_of_custody` writes the human-readable document for `format=txt`
    and `format=md` (it wrote JSON into a `.txt`), and registers every file it
    writes with category `chain-of-custody`. A registration failure is returned
    as an error instead of leaving a silently unregistered custody file
    (`tests/unit/test_tui_callback_case_flows.py`).
  - The auth log is hash-chained and its reader returns a verdict
    (`ok`/`empty`/`legacy`/`failed`) instead of swallowing decode errors, so a
    deleted or edited line is reported rather than read as a shorter log
    (`tests/gui/test_auth_log.py`).
  - The comparison report matches artifacts by stored path. Matching on
    `artifact_id` paired unrelated files, because ids restart in every case
    (`artifact-0001` exists in both), and reported the pair as `changed`
    (`tests/unit/test_reporting_html.py`).
  - `analyze_pcap` no longer reads a whole capture into memory. The raw text scan
    is bounded by `_RAW_TEXT_SCAN_LIMIT_BYTES` (64 MiB) and scapy packets are
    streamed through `PcapReader`; packet text still comes from the native reader
    and the scapy pass. Case enrichment parses each capture once instead of
    twice (`tests/unit/test_capture_memory_limits.py`).
  - Report generation and `report chain-of-custody` hash each artifact once.
    `build_report_context` built the inventory and then asked the integrity
    report for another; `case_integrity_report` now accepts the inventory to
    reuse, and the custody command builds its evidence list once
    (`tests/unit/test_report_evidence_hashing.py`).
  - `case_manifest.json` records written by a newer build still open: unknown
    fields are ignored (and logged) instead of raising `TypeError`
    (`tests/unit/test_manifest_forward_compat.py`).
  - `run_process` spools tool output to a temporary file and reports a timeout
    as `timed_out=True` with `return_code == -1`, rather than keeping the whole
    stream in memory before truncating or raising `TimeoutExpired` through
    callers that report a status. Callers branch on the flag, not on the
    message (`tests/unit/test_process_runner.py`).

### Fixed (2026-10-24 third audit)

- **Reading an evidence database no longer rewrites it.** `dfs forensics sqlite`
  and the extraction parsers opened every database with
  `sqlite3.connect(str(path))` — read-write. SQLite uses that permission: it
  checkpoints a `-wal` into the main file when the last connection closes and
  rolls a hot journal forward, so a WAL-mode database (the default on Android
  for years) changed bytes and lost its sidecars when an examiner merely looked
  at it. The next custody check then reported the artifact as modified, against
  the manual's "Raw, unmodified extracted artifacts". Every reader in
  `dfs/modules/{extraction,forensics,credentials}` now opens through
  `dfs/core/sqlite_io.py:read_only_uri`; the IOC cache and the case store stay
  read-write because the tool owns those. On the audit's reproduction the file
  now hashes `5c9dec18…` before and after the command, with `-wal`/`-shm` still
  present (previously `3e060bfe…` and both deleted). The analyzer and a Chrome
  history read each hash a WAL copy and its directory listing around the read,
  and `tests/unit/test_sqlite_evidence_reads.py` walks the packages so a parser
  added later cannot open read-write.
- **The deauthentication capture records the ESSID it was given.**
  `deauth_capture` accepted `essid` and then built the real result with
  `HandshakeInfo(..., essid="Target Network")` — the constant the other three
  construction sites had already shed — so `--deauth --essid CorpWiFi` recorded a
  capture under a name that belongs to no network, and every later correlation by
  ESSID attributed the handshake to it. Only the dry-run branch read the
  parameter, which is why the CLI test asserting that a known ESSID is passed
  through still passed: it exercised `capture`, never `deauth_capture`.
- **`dfs exploit --case-dir` now reaches every subcommand, and a record filename
  is a safe component.** The case named once at the group was bound to the
  authorization scope, but each subcommand read its own `--case-dir`, so all but
  `handshake-capture` ran, printed success and wrote nothing into the case — and
  the authorization trail is an in-process list, so nothing survived the run.
  The fallback is a property of the command class now (`ScopeCaseCommand`),
  applied to all 30 commands that accept `--case-dir`, and a test walks the
  command tree so one added later without it fails the suite. Writing the record
  exposed the next defect along the same line: filenames interpolated the SSID,
  target or package name raw, so a separator in one raised *after* the action had
  already run (`rogue_ap_Corp/WiFi.json` was a `ValueError`, `Corp:WiFi` a
  `WinError 87`). `safe_record_name` reduces each value to one component
  (`rogue_ap_Corp_WiFi.json`), and a group-level run of a command with no case
  still writes nothing, as before.

### Fixed (2026-10-24 audit)

- **The fuzz corpus no longer depends on the machine that generated it.**
  `scripts/gen_fuzz_corpus.py` built every frame as `Ether()`, so scapy filled
  both Ethernet addresses from the host adapter: the committed pcap seeds carried
  this workstation's MAC address, and `--check` (plus its two drift tests) could
  never pass anywhere else. Both addresses are now pinned to fixed documentation
  values, the generator refuses to emit a frame that carries anything else, and
  the six affected seeds were regenerated. `python
  scripts/gen_fuzz_corpus.py --check` exits 0, so the corpus guard is green on a
  second machine.
- **A keystore database that cannot be read is no longer "a device with no
  keys".** `parse_keystore2_sqlite` ended in `except Exception: return []`, so a
  truncated or half-written `keystore2.sqlite` produced the same inventory as an
  empty one. It now accepts the `AcquisitionLog` the passkey reader already uses
  and records every failed read; `KeystoreInventory` carries `status`
  (`ok`/`empty`/`failed`) and `acquisition_errors`, so the report and the GUI can
  tell "no keys" from "not read".
- **An integrity report that could not be computed no longer renders as a clean
  case.** The manifest viewer wrapped `case_integrity_report` in
  `except Exception: self._integrity = {}`, and the Integrity tab rendered that
  as Verified 0 / Modified 0 / Missing 0 in success colours. The tab now has
  three states — computed, unavailable (a warning naming the error, with the
  numeric table suppressed) and case not loaded.
- **A failed authorization-record write is reported.** A confirm-gated action
  wrote its audit record inside `except Exception: pass`, then reported success;
  on a read-only case directory the bundle shipped without the record and nobody
  was told. The failure now raises an error banner and a log line naming the log
  path, and travels in the action result as
  `authorization_record: {ok: false, error, path}`.
- **A missing `tshark` is no longer a handshake capture timeout.** The check
  returned `False` for both "no handshake in this file" and "tshark could not
  run", so `capture()` slept out its timeout and reported the evidence absent.
  `_check_handshake` now returns `HandshakeCheck.FOUND` / `NOT_FOUND` /
  `CANNOT_CHECK`; an unverifiable capture stops at once as `FAILED` with
  "tshark unavailable: the handshake capture was not verified".
- **Unpacking no longer refuses a filename that merely contains `..`.** The
  traversal control tested for the substring, so an APK shipping
  `assets/a..b.js` failed the whole unpack. `..` is rejected as a path
  component, which the component check and the resolved-path containment check
  already enforce.
- **A `.tar` backup is extracted within a byte budget.** Members were written
  whole, so a crafted backup could fill the volume the case lives on. Both
  formats now share `copy_entry_bounded` in `dfs/core/path_safety.py`: the
  declared size is refused before a file is created and the running total is
  bounded per member and per archive.
- **Raw `.ab` extraction skips the whole header, and refuses ciphertext.** The
  header is four text lines, not 24 bytes; a fixed skip started the payload four
  bytes into an `AES-256` header. The four lines are parsed (and reused by
  `analyze_backup`'s validator), and an encrypted backup is refused with a
  message saying the bytes after the header are ciphertext, not a tar payload —
  previously they were copied out and called a payload.
- **`dfs --version` no longer imports the whole command tree.** Every command
  group was imported at module scope, and importing `cli_instrumentation` pulled
  in the logging stack, so printing a version cost 1.6 s. Command groups are now
  registered lazily and resolved on first use (the action catalogue walks them
  through `list_commands`/`get_command`), and the instrumentation imports its
  logger inside the call. Measured: import of `dfs_headless_cli.main` 1,597 ms →
  **198 ms**, and `dfs --version` **353–361 ms** wall, with no `dfs.core.adb`
  import on that path.
- **The auth log appends in constant time.** `append_auth_record` read and
  parsed the entire log to find the previous hash, so the write grew with the
  case (11.9 ms per append at 100 records, 16.0 ms at 800). `_last_entry_hash`
  reads a 64 KiB tail window instead, growing it only when a single record is
  larger; the chain format and its verification are unchanged.
- **A bundle export cannot silently widen to everything.** A manifest that
  failed to load produced empty filter lists, which both the dialog and
  `export_case_bundle` read as "all", so an operator scoping an export got the
  whole case. `_discover_bundle_filters` now returns the error; the dialog warns
  that no filters can be offered, states that Export will include every
  artifact, and keeps the Export button disabled until that is acknowledged.
- **The 8 MB archive-scan ceiling has one source again.** `_code_signals`
  declared a fresh `8 * 1024 * 1024` literal in the same change that aliased
  `secrets.MAX_ENTRY_BYTES` to `_archive_reads.MAX_ENTRY_BYTES`; it now aliases
  the same constant, so raising the ceiling cannot silently leave one reader
  behind.

- **A Wi-Fi capture is verified against the file airodump-ng wrote.** The
  monitor check looked for `<prefix>.cap`, but `airodump-ng -w <prefix>` writes
  `<prefix>-01.cap` (rotating to `-02`), so a real capture could not be
  recognised. The capture loop now checks every `<prefix>*.cap` and records the
  file that actually held the handshake in `HandshakeInfo.handshake_file`;
  absence of a file yet is "nothing captured so far", not a failed check. This
  closes the audit's one needs-validation item without a Linux capture host —
  the fix no longer depends on the naming that could not be reproduced here.
  `HandshakeCheck` is also re-exported from the wifi package.
- **The keystore inventory artifact carries its keys and its read status.**
  `run_keystore_workflow` wrote only the directory listings, so the JSON
  artifact said nothing about key entries and could not record that the database
  had not been read. It now includes `key_entries`, `key_entry_count`,
  `hardware_backed_count`, `status` and `acquisition_errors`, and the case
  artifact metadata records the status.
- **Table names taken from a device database are quoted in the two extraction
  helpers.** `_browser_common._table_columns` and `messaging._table_columns`
  interpolated the name into `PRAGMA table_info(...)` unquoted; both now use
  `dfs/core/sqlite_io.quote_identifier`, so a hostile table name is read as a
  name rather than executed. Both helpers are currently uncalled, which is why
  the control is pinned by a test rather than a call site.
- **The authorization log is private by default.** A new log file is created
  `0600` and its directory `0700` (POSIX; on Windows `chmod` only touches the
  read-only attribute), instead of inheriting the process umask while it holds
  action ids, redacted serials and operator names. An existing file keeps the
  mode it was given.
- **The footprint gate walks the source, not the build trees beside it.**
  `source_files()` filtered local-only paths *after* `rglob` had enumerated
  them, so every measurement in a working tree with `.venv`, `.venv-312`,
  `target` and `build` present cost 54 s — and the four measurements in
  `tests/unit/test_footprint_policy.py` crossed the configured 120 s per-test
  timeout, which failed the suite. The walk now prunes local-only directories
  before descending: 0.09 s for the same 939 files, and the gate's own test
  passes under the configured timeout again.
- **A captured handshake is written inside the case, not the system temp
  directory.** `capture()` and `deauth_capture()` defaulted `output_dir` to
  `tempfile.gettempdir()`, and `dfs exploit wifi handshake-capture` passed none,
  so the `.cap` worth cracking landed in `%TEMP%` (or `/tmp`) — outside the
  case's hashes, its custody log and the bundle a second examiner receives —
  while the case held only a JSON path to it. `output_dir` is now a required
  keyword argument, the command takes the destination from `--case-dir` (its
  `derived/` directory, where the JSON record already went) or from `--output`'s
  parent, and refuses with a usage error when neither is given. A dry run now
  reports the file airodump-ng would write under that directory instead of a
  `<temp>` path nothing creates.
- **A captured handshake no longer reports a network name it never observed.**
  `HandshakeInfo(..., essid="Target Network")` filled the field with a constant
  at all four construction sites, so a capture from `CorpWiFi` was recorded —
  and written into `<case>/derived/handshake_<bssid>.json` — under a name that
  belongs to no network. `essid` is now supplied by the caller (`--essid` on
  `dfs exploit wifi handshake-capture`, from a scan) and is `None` when nothing
  was read, so "not observed" is distinguishable from a real name.
- **Raw `.ab` extraction is bounded like every other extractor.** The `.tar`
  branch streamed through `copy_entry_bounded` while the `.ab` branch used
  `shutil.copyfileobj`, so a payload over the ceiling was copied whole and
  filled the volume the case lives on, surfacing as a generic `OSError` instead
  of an overrun. The payload now streams through the same budget, and a refused
  copy leaves no truncated `raw_backup_data.bin` that could read as evidence.
- **`dfs --help` no longer imports the commands it lists.** The lazy group
  answered Click's request for each command object by importing that command's
  module to read one line of help, so a page that only lists names cost 1.7–2.0 s
  and pulled in the ADB client and the case store. The short help now lives
  beside the module path in `_LAZY_COMMANDS`, and the help renders from a
  temporary placeholder that is removed afterwards: the output is byte-identical
  to a render through the real commands, while no command module is imported. A
  test pins the table to the commands it names, so the two cannot drift.
- **A device with no Keystore 2.0 database no longer reads as a failed one.**
  Every exception from the database pull was recorded as an acquisition failure,
  so a pre-Android-8 device — which has no `keystore2.sqlite` at all — came back
  `failed` and marked a complete inventory as partial. adb's "No such file or
  directory" for that path is now treated as absence, with no record; a refused
  or timed-out pull is still a failure, and `OSError` is excluded so a missing
  `adb` binary cannot masquerade as an absent file on the device.

### Removed

- The unused ADB surface: `AsyncAdbClient`,
  `AdbClient.backup/restore/push_directory/pull_directory/is_tcp_device/tcp_port/disconnect`,
  and `dfs/core/_adb_operations.py` had no production caller. `backup()` also
  reported `True` for a partial file left by a failed transfer. Also removed the
  unreachable USB-scan branch, the uncalled
  `AuthorizationScope.requires_confirmation`, and a duplicated
  `evidence_item_count` key in the report's metric labels.

### Known issues

- The 100.8 MiB pre-merge archive was read by the intent check above **before it
  was deleted**; that archive no longer exists (see Fixed).
- ~~No wheel could be built or inspected on this machine~~ — resolved 2026-10-17.
  `uv build` produces `dfs-1.1.0-cp312-abi3-win_amd64.whl` beside a sdist of
  roughly 790 KB, with **no `.pdb`**, nothing over 100 MB, and the extension
  present; `scripts/check_footprint.py --check-artifacts` reports no local-only
  content. Rank 7's "verified by CI only" caveat no longer applies. Note that `uv`
  strips `CARGO` from its build environment: maturin only finds `cargo` when it is
  on PATH (`$HOME/.cargo/bin` is enough — Git Bash converts it for native
  children), which is why the build failed here before.

  Re-measured 2026-10-20 with `uv build --wheel` after that PATH fix, so these
  figures are current rather than carried forward: **10,977,330 bytes (10.5 MiB),
  309 entries, 32,084,376 bytes (30.6 MiB) unpacked**, no `.pdb`, nothing over
  100 MB, `dfs/dfs_core.pyd` present, and `--check-artifacts` exit 0. That is two
  entries more than the 307 counted on 2026-10-17, whose "10.9 MB / 30.5 MB"
  figures mixed decimal and binary units — hence the byte counts here. The sdist
  was last rebuilt 2026-10-18 (794,182 bytes) and was not rebuilt in this pass.
  `dist/` is not kept in the tree.
- ~~The declared Python floor (`>=3.12`) is not green yet~~ — resolved 2026-10-18.
  The access violation was a teardown race in `DevicePoller`, fixed by delivering
  results on the event-loop thread (see Fixed). Re-measured 2026-10-18: a single
  unfiltered 3.12 run is green — 1,723 passed, 8 skipped, exit 0 — and the
  `-m "not integration"` gate, which is what `scripts/check_python_floor.py`
  runs, is 1,718 passed, 1 skipped, 12 deselected.

- `cargo deny check` is green with twelve documented ignores, not because the
  tree is clean. Measured for the first time on 2026-10-17 (cargo-deny 0.20.2):
  14 findings. Three were fixed outright — yanked `spin` 0.9.8 -> 0.9.9,
  `crossbeam-epoch` 0.9.18 -> 0.9.21, `yara-x` 1.16 -> 1.21. The other twelve are
  transitive through `yara-x` 1.21, the newest release, which pins `wasmtime` 45,
  `zip` 8 and `pyo3` 0.28 while the fixes require wasmtime >=46/48/49, zip >=9 and
  pyo3 >=0.29. `pyo3` cannot be raised on its own either: `yara-x` links the same
  `links = "python"` native library, so Cargo refuses two versions (both attempts
  failed to resolve). The affected features are not driven by this tool — nothing
  under `dfs-core/src` or `dfs/` references wasm or crx, so yara-x's WASM engine
  and CRX/zip module never execute. Every ignore in `deny.toml` names its crate
  and must be deleted when `yara-x` raises its dependencies.

  `[licenses].allow` used to carry dead entries. The 2026-10-18 run was recorded
  as "one `unmatched license allowance` warning for `bzip2-1.0.6`", but that was
  only the last of four: with all four present, `cargo deny check` prints four
  `license-not-encountered` warnings — `bzip2-1.0.6`, `MIT-0`, `CC0-1.0` and
  `MPL-2.0` — because nothing in the graph resolves to any of them. All four were
  removed on 2026-10-20, so the allow list names only licenses this tree actually
  uses; a dependency that brings a new one now fails the check instead of
  disappearing into a list of allowances nobody is watching. Nothing was loosened
  to get there — the twelve advisory ignores are untouched. Re-run 2026-10-20:
  exit 0, zero warnings, `advisories ok, bans ok, licenses ok, sources ok`.
- `cargo fuzz` cannot *run* a target on this host, but no longer because something
  is missing: `cargo-fuzz` 0.13.2 and nightly 1.101.0 are installed, and
  `cargo +nightly fuzz list` resolves all five targets **when run from
  `dfs-core/fuzz/`** — the fuzz crate is deliberately its own workspace (it must
  not be a member of the product workspace), so from the repository root the same
  command fails with `could not read the manifest file: <root>/fuzz/Cargo.toml`.
  It could not resolve the targets at all before, because `fuzz/Cargo.toml`
  lacked the `[workspace]` table Cargo requires for a package outside the
  workspace. libFuzzer needs `-Zsanitizer=address`, which
  Rust does not support for the `x86_64-pc-windows-msvc` target: `cargo fuzz
  build` fails compiling `wasmtime`/`pyo3` under `--cfg asan`. Running a target
  needs Linux (or WSL) or the scheduled job, so the fuzzing evidence from this
  host remains the stable replay harness: 28 seeds plus the deterministic
  mutation sweep through the same five entry points, 0 crashes. Re-counted
  2026-10-18: 2,144 mutants — 128 per in-memory seed (16 seeds) and 8 per file
  seed (12 seeds); the previously recorded 2,152 no longer matched the corpus.

Test totals at the time of that change: **1667 Python tests, 0 failed, 0 errors,
1 skipped**
(exit 0) across the whole tree in a **single process**, which the leaked `QThread`
used to make impossible. (Re-measured 2026-10-18: **1,723 passed, 8 skipped, 0
failed, 0 errors**, exit 0 in one 3.12 process; the counts below are the state at
the time of that change.) The suite grew by 66 tests for the eight tracks (7 for the
module reference, 12 for the packaging specs, 2 for the onboarding failure path, 13
for the ADB rate limiter, 21 for acquisition failures and the partial-acquisition
report, 5 for the footprint policy, 6 for the frida bridge provenance) and by 4 for
`tests/gui/test_diagnostic_worker_lifecycle.py`.

On the Rust side, `cargo test --workspace -- --skip test_scan_common_ports` is
**288 tests, 0 failed** (the skipped test scans the live network, which this host
cannot reach; it is the one test the environment withholds, not a failure).
`cargo clippy --workspace --all-targets -- -D warnings`, `cargo fmt --all
--check`, `cargo deny check`, `ruff check`, `ruff format --check` and `ty check`
are all clean.

Measured with `--junitxml` because pytest's stdout drops the summary line when it
is redirected in this shell. The whole tree now runs in one process; the per-file
GUI run remains available but is no longer required.

<!-- Track: conductor/archive/fix_docs_layout_and_author_the_module_reference_20261016 -->
