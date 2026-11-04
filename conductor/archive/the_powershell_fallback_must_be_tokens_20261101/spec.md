# Feature Specification: The PowerShell fallback must be tokens

## Overview

`Get-DfsCommand` in `scripts/Dfs.psm1` returned the string `'python -m dfs'` when
`dfs` was not on PATH, and `Invoke-DfsJson`, `Get-DfsSubcommands` and
`Invoke-Dfs` invoked it as one executable name. PowerShell resolves that whole string as a program and
throws, so on the one host the fallback exists for every cmdlet failed.
`Get-DfsDevices` swallowed the throw into `@()`, which made a failed listing
indistinguishable from no device attached — the "failed read as absent" defect
in the wrapper.

`Invoke-DfsJson` had the same shape one layer down: `$Command` is a single
string such as `'device list'`, passed as one argument, so a working fallback
would still have asked the CLI for a command named `device list`.

Found as `ENHANCE-4` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Resolve the command as an executable plus its prefix arguments.
- Pass each argument as its own token.
- Prove it by executing the module, not by reading it.

## Scope

**In:** `Get-DfsCommand`, a new internal `Invoke-DfsExec`, and the three call
sites in `scripts/Dfs.psm1`.

**Out:** the module's exported surface, its caching, and the completion tables.

## Acceptance criteria

- [x] `Get-DfsCommand` returns `@('dfs')` or `@('python','-m','dfs')` /
      `@('python3','-m','dfs')`, never a space-joined string.
- [x] The fallback reaches a stand-in `python.cmd` as the four tokens
      `-m dfs device list`, proven by a test that runs `pwsh` against the real
      module with a PATH that has Python but no `dfs`.
- [x] With the console script on PATH, `Get-DfsSubcommands` still parses the
      help output and `Get-DfsDevice` returns an empty list instead of throwing.
