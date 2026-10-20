#requires -Version 5.1
<#
.SYNOPSIS
    Fail when Dfs.psm1's hardcoded completion tables drift from the real CLI.

.DESCRIPTION
    `scripts/Dfs.psm1` completes `dfs device|extract|forensics|crack|apk|case|report`
    from tables written as literals inside the completer scriptblock. Those literals
    do not read the CLI: a renamed subcommand or a new extraction type silently
    leaves the completer offering something the CLI rejects, or omitting something
    it accepts. Nothing ran this file before, and it only printed text when it did,
    so it could not fail.

    This script is the guard. It extracts every `$<group>Subcmds = @(...)` and
    `$<group>Types = @(...)` literal from the module source, asks the installed CLI
    for its help, and exits non-zero if any literal name is not in that help.

    The CLI is located through $env:DFS_CMD (a command, optionally with arguments),
    or `dfs` on PATH. Point it at a checkout with, for example:
        $env:DFS_CMD = 'uv run dfs'
        pwsh -File scripts/test-completion.ps1
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Table name -> the CLI group whose help must contain the table's entries.
$Groups = @{
    'device'   = 'device'
    'extract'  = 'extract'
    'forensic' = 'forensics'
    'crack'    = 'crack'
    'apk'      = 'apk'
    'case'     = 'case'
    'report'   = 'report'
    'network'  = 'network'
    'security' = 'security'
    'runtime'  = 'runtime'
    'exploit'  = 'exploit'
    'intel'    = 'intel'
    'wallet'   = 'crypto-wallet'
    'ai'       = 'ai'
}

function Resolve-DfsInvocation {
    <#
    .SYNOPSIS
        Return the CLI as a token array, or $null when it is not installed.
    #>
    if ($env:DFS_CMD) {
        $parts = @($env:DFS_CMD -split '\s+' | Where-Object { $_ })
        if ($parts.Count -gt 0) { return $parts }
    }
    if (Get-Command dfs -ErrorAction SilentlyContinue) { return @('dfs') }
    return $null
}

function Invoke-DfsHelp {
    param(
        [string[]]$Command,
        [string[]]$Arguments = @()
    )

    $exe = $Command[0]
    $prefix = @()
    if ($Command.Count -gt 1) { $prefix = $Command[1..($Command.Count - 1)] }

    # Help goes to a merged stream; a non-zero exit is not fatal here because we
    # only care whether the words appear. The caller reports an empty surface.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & $exe @prefix @Arguments --help 2>&1 | Out-String
    }
    catch {
        $output = ''
    }
    finally {
        $ErrorActionPreference = $previous
    }
    return $output
}

function Get-SurfaceWords {
    <#
    .SYNOPSIS
        Every command name and `{choice|choice}` token the help text advertises.
    #>
    param([string]$Text)

    $words = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::Ordinal)
    $inCommands = $false

    foreach ($line in ($Text -split "`r?`n")) {
        if ($line -match '^\s*Commands:\s*$') {
            $inCommands = $true
            continue
        }
        if ($inCommands) {
            if ($line -match '^\S') {
                $inCommands = $false
            }
            # Click pads command rows with two spaces when a description
            # follows, and leaves a bare name for subcommand groups (e.g.
            # `  connect`), so accept both shapes.
            elseif ($line -match '^\s+([\w][\w-]*)(?:\s{2,}\S|\s*$)') {
                [void]$words.Add($Matches[1])
                continue
            }
        }

        # Click renders argument choices inline: `TYPE {sms|contacts|...}`.
        foreach ($brace in [regex]::Matches($line, '\{([^{}]+)\}')) {
            foreach ($choice in ($brace.Groups[1].Value -split '\|')) {
                $word = $choice.Trim()
                if ($word -match '^[\w][\w-]*$') { [void]$words.Add($word) }
            }
        }
    }
    # Leading comma: a HashSet enumerates into its members on return, and the
    # caller then has a string (no .Count under StrictMode 5.1) instead of a set.
    return , $words
}

function Get-CompleterTables {
    <#
    .SYNOPSIS
        Parse `$<name>Subcmds = @('a', 'b')` / `$<name>Types = @(...)` literals.
    #>
    param([string]$Source)

    $tables = [ordered]@{}
    $pattern = '\$(\w+?)(?:Subcmds|Types)\s*=\s*@\(([^)]*)\)'
    foreach ($declaration in [regex]::Matches($Source, $pattern)) {
        $name = $declaration.Groups[1].Value
        $entries = @(
            [regex]::Matches($declaration.Groups[2].Value, "'([^']+)'") |
                ForEach-Object { $_.Groups[1].Value }
        )
        if ($entries.Count -gt 0) { $tables[$name] = $entries }
    }
    return $tables
}

# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

$failures = 0
function Write-Failure {
    param([string]$Message)
    Write-Host "FAIL  $Message" -ForegroundColor Red
    $script:failures++
}

$command = @(Resolve-DfsInvocation)
if ($command.Count -eq 0 -or -not $command[0]) {
    Write-Host 'FAIL  dfs not found: set $env:DFS_CMD or put dfs on PATH' -ForegroundColor Red
    exit 1
}
Write-Host "CLI   $($command -join ' ')" -ForegroundColor Cyan

$modulePath = Join-Path $PSScriptRoot 'Dfs.psm1'
if (-not (Test-Path -LiteralPath $modulePath)) {
    Write-Host "FAIL  module not found: $modulePath" -ForegroundColor Red
    exit 1
}
Import-Module $modulePath -Force

# The completer must actually be registered, or none of the tables matter.
# PowerShell 7 does not expose native completers through TabExpansion2's own
# script block, so check the registration the module performs instead.
$moduleSource = Get-Content -LiteralPath $modulePath -Raw
if ($moduleSource -notmatch 'Register-ArgumentCompleter\s+-Native\s+-CommandName\s+dfs') {
    Write-Failure 'Dfs.psm1 does not register a native argument completer for dfs'
}
else {
    Write-Host 'PASS  native completer registered for dfs' -ForegroundColor Green
}

$topLevel = Get-SurfaceWords (Invoke-DfsHelp -Command $command)
if ($topLevel.Count -eq 0) {
    Write-Failure 'could not read any top-level commands from CLI help'
}

$tables = Get-CompleterTables $moduleSource
if ($tables.Count -eq 0) {
    Write-Failure 'found no hardcoded completion tables in Dfs.psm1'
}

foreach ($name in $tables.Keys) {
    $entries = $tables[$name]
    if (-not $Groups.ContainsKey($name)) {
        Write-Failure "table '$name' has no CLI group mapping; add one to `$Groups"
        continue
    }

    $group = $Groups[$name]
    if ($topLevel.Count -gt 0 -and -not $topLevel.Contains($group)) {
        Write-Failure "group '$group' (table '$name') is not a top-level CLI command"
        continue
    }

    $helpText = Invoke-DfsHelp -Command $command -Arguments @($group)
    $surface = Get-SurfaceWords $helpText
    if ($surface.Count -eq 0) {
        Write-Failure "no help output for 'dfs $group' (table '$name'; $($helpText.Length) chars)"
        continue
    }

    $missing = @($entries | Where-Object { -not $surface.Contains($_) })
    if ($missing.Count -eq 0) {
        Write-Host "PASS  $name ($($entries.Count) entries in 'dfs $group')" -ForegroundColor Green
    }
    else {
        Write-Failure "$name has entries 'dfs $group' does not accept: $($missing -join ', ')"
    }
}

if ($failures -gt 0) {
    Write-Host "`n$failures check(s) failed: completion tables drifted from the CLI" -ForegroundColor Red
    exit 1
}

Write-Host "`nAll completion tables match the CLI" -ForegroundColor Green
exit 0
