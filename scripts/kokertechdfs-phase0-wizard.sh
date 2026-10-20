#!/usr/bin/env bash
# KokertechDFS Phase-0 branding decision wizard.
# Guide-only: this script intentionally writes no files, secrets, or environment values.
set -euo pipefail

TOTAL_STAGES=4
CURRENT_STAGE=0

say() {
  printf '%s\n' "$*"
}

step() {
  printf '\n→ %s\n' "$*"
}

stage() {
  CURRENT_STAGE=$((CURRENT_STAGE + 1))
  printf '\033[2J\033[H'
  printf 'KOKERTECHDFS PHASE 0  |  Stage %d/%d\n' "$CURRENT_STAGE" "$TOTAL_STAGES"
  printf '%s\n\n' '────────────────────────────────────────'
  say "$1"
  printf '\n'
}

confirm() {
  local answer
  while true; do
    read -r -p "$1 [y/N] " answer
    case "${answer,,}" in
      y|yes) return 0 ;;
      n|no|"") return 1 ;;
      *) say 'Please answer y or n.' ;;
    esac
  done
}

pause() {
  read -r -p 'Press Enter to continue…' _
}

stage 'Confirm the KokertechDFS product identity'
step 'Use these values for the Phase-0 branding constants:'
say '  Product:    KokertechDFS'
say '  Expansion:  Kokertech Devices Forensics and Security'
say '  Folder:     <repo>/kokertechdfs/'
say '  Tagline:    Devices. Forensics. Security.'
say '  Theme:      neon green on near-black, terminal/Matrix inspired'
say 'No values are captured or written by this wizard.'
confirm 'Do these identity values look correct?' || {
  say 'Identity was not approved. Stop here and revise the branding decisions.'
  exit 1
}
pause

stage 'Review optional brand assets'
step 'Check whether you already have assets for the implementation team:'
say '  • Logo artwork (SVG or PNG)'
say '  • Windows icon (ICO)'
say '  • Product font choice or licensed font files'
say '  • Existing Kokertech color or logo guidelines'
say
say 'If assets exist, note their paths for the implementation task.'
say 'If none exist, the scaffold will use the documented Matrix placeholders.'
say 'This wizard does not copy, upload, or persist asset paths.'
confirm 'Have you reviewed and noted the available assets?' || {
  say 'Asset review was not confirmed. Gather the files or choose placeholders first.'
  exit 1
}
pause

stage 'Confirm the distribution decisions'
step 'Phase 0/packaging decisions currently recorded in the project docs:'
say '  • Primary target: Windows'
say '  • GUI stack: PySide6'
say '  • Console executable: kokertechdfs.exe'
say '  • Windowed executable: kokertechdfs-gui.exe'
say '  • Both executables share one frozen bundle'
say '  • Existing CLI, TUI, and classic interactive modes remain available'
say 'No credentials, installer settings, or package files are changed.'
confirm 'Should implementation proceed with these distribution decisions?' || {
  say 'Distribution decisions were not approved. Update the architecture spec first.'
  exit 1
}
pause

stage 'Confirm the launch contract'
step 'The Phase-0 implementation should preserve these launch paths:'
say '  kokertechdfs                  → desktop GUI'
say '  kokertechdfs-gui              → windowed desktop GUI'
say '  dfs                           → existing Rust TUI (default)'
say '  dfs --cli health              → headless health check'
say '  dfs interactive               → classic menu'
say '  dfs                     → retired (Q11b); no legacy alias'
say 'The final implementation must verify each path and run the existing test suites.'
say 'This wizard records no command output and makes no code changes.'
confirm 'Is this launch contract approved?' || {
  say 'Launch contract was not approved. Stop before implementation.'
  exit 1
}

printf '\n\033[1;32mPhase-0 review complete.\033[0m\n'
say 'Approved: product identity, asset review, distribution decisions, and launch contract.'
say 'Next implementation step: create branding.py and the kokertechdfs launcher scaffold.'
say 'No files, secrets, environment variables, or assets were written.'
