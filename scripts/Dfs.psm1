<#
.SYNOPSIS
    Dfs PowerShell Module - Advanced tab completion and helper functions

.DESCRIPTION
    This module provides:
    - Rich tab completion for Dfs subcommands, options, and arguments
    - Device serial completion (via `dfs device list`)
    - Case ID completion (via `dfs case artifacts`)
    - Helpful wrapper functions for common workflows

.INSTALLATION
    Copy this file to one of your PowerShell module paths:
    - $HOME\Documents\PowerShell\Modules\Dfs\Dfs.psm1
    - Or run: Install-Module -Name Dfs (when published to PSGallery)

.EXAMPLE
    Import-Module Dfs
    dfs device list<TAB>  # Completes device serials
    dfs extract sms -s <TAB>  # Completes device serials
    dfs case summary --case-dir <TAB>  # Completes case directories
#>

#requires -Version 5.1

using namespace System.Management.Automation
using namespace System.Collections.Generic

# Module metadata
$moduleInfo = @{
    ModuleVersion = '1.3.0'
    GUID          = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
    Author        = 'Dfs Team'
    CompanyName   = 'Dfs'
    Copyright     = '(c) 2025 Dfs. All rights reserved.'
    Description   = 'Advanced PowerShell tab completion and helpers for Dfs Android security toolkit'
    PowerShellVersion = '5.1'
    Tags          = @('android', 'forensics', 'security', 'dfs', 'tab-completion')
    PrivateData   = @{
        PSData = @{
            ProjectUri   = 'https://github.com/StallionNz/Dfs'
            LicenseUri   = 'https://www.gnu.org/licenses/gpl-3.0.html'
            ReleaseNotes = 'Initial release with subcommand, device serial, and case ID completion'
        }
    }
}

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
$script:DfsCmd = 'dfs'
$script:CacheTimeout = 300  # 5 minutes
$script:DeviceCache = @{}
$script:CaseCache = @{}
$script:LastCacheUpdate = @{}
$script:UseCache = $true

# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

function Get-DfsCommand {
    <#
    .SYNOPSIS
        Get the Dfs command to use, as an executable plus its prefix arguments.
    .DESCRIPTION
        Returns a token array: @('dfs') for an installed console script, or
        @('python','-m','dfs') for the fallback. The fallback is three arguments,
        not one executable name — `& 'python -m dfs'` asks PowerShell to resolve a
        program by that whole name and throws, which is what every cmdlet did on a
        host without `dfs` on PATH. Callers splat the array through
        Invoke-DfsExec; the leading comma keeps a one-element array from being
        unrolled to a bare string on return.
    #>
    if (Get-Command dfs -ErrorAction SilentlyContinue) {
        return , @('dfs')
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return , @('python', '-m', 'dfs')
    }
    if (Get-Command python3 -ErrorAction SilentlyContinue) {
        return , @('python3', '-m', 'dfs')
    }
    return $null
}

function Invoke-DfsExec {
    <#
    .SYNOPSIS
        Run the resolved Dfs command, passing every token as its own argument.
    .PARAMETER DfsCommand
        The token array from Get-DfsCommand; element 0 is the executable.
    .PARAMETER Arguments
        Arguments to append after the command's own prefix.
    #>
    param(
        [string[]]$DfsCommand,
        [string[]]$Arguments = @()
    )

    $exe = $DfsCommand[0]
    $prefix = @()
    if ($DfsCommand.Count -gt 1) {
        $prefix = $DfsCommand[1..($DfsCommand.Count - 1)]
    }
    & $exe @prefix @Arguments
}

function Invoke-DfsJson {
    <#
    .SYNOPSIS
        Run a Dfs command and return parsed JSON output
    .PARAMETER Command
        The Dfs command to run (without 'dfs' prefix)
    .PARAMETER UseCache
        Whether to use cached results (default: $true)
    #>
    param(
        [string]$Command,
        [switch]$UseCache = $true
    )

    $cmd = Get-DfsCommand
    if (-not $cmd) {
        Write-Error "Dfs not found. Install with: pip install dfs"
        return $null
    }

    $fullCmd = "$($cmd -join ' ') $Command --format json"
    try {
        # $Command arrives as one string holding several arguments ('device list'),
        # so it is split as well: passed whole, every listing asked the CLI for a
        # command literally named 'device list'.
        $arguments = @($Command -split '\s+') + @('--format', 'json')
        $output = Invoke-DfsExec -DfsCommand $cmd -Arguments $arguments 2>$null
        if ($LASTEXITCODE -eq 0 -and $output) {
            return $output | ConvertFrom-Json
        }
    } catch {
        Write-Debug "Dfs command failed: $fullCmd - $_"
    }
    return $null
}

function Get-DfsDevices {
    <#
    .SYNOPSIS
        Get list of connected ADB devices (cached)
    #>
    $cacheKey = 'devices'
    $now = [DateTime]::UtcNow

    if ($script:UseCache -and $script:DeviceCache.ContainsKey($cacheKey) -and
        $script:LastCacheUpdate.ContainsKey($cacheKey) -and
        ($now - $script:LastCacheUpdate[$cacheKey]).TotalSeconds -lt $script:CacheTimeout) {
        return $script:DeviceCache[$cacheKey]
    }

    $devices = Invoke-DfsJson -Command 'device list'
    if ($devices) {
        $script:DeviceCache[$cacheKey] = $devices
        $script:LastCacheUpdate[$cacheKey] = $now
        return $devices
    }
    return @()
}

function Get-DfsCases {
    <#
    .SYNOPSIS
        Get list of case directories (cached)
    #>
    $cacheKey = 'cases'
    $now = [DateTime]::UtcNow

    if ($script:UseCache -and $script:CaseCache.ContainsKey($cacheKey) -and
        $script:LastCacheUpdate.ContainsKey($cacheKey) -and
        ($now - $script:LastCacheUpdate[$cacheKey]).TotalSeconds -lt $script:CacheTimeout) {
        return $script:CaseCache[$cacheKey]
    }

    # Try to find case directories
    $cases = @()
    $basePaths = @(
        "$HOME\cases",
        "$HOME\Documents\cases",
        ".\cases",
        ".\Dfs\cases"
    )

    foreach ($base in $basePaths) {
        if (Test-Path $base) {
            $dirs = Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue
            foreach ($d in $dirs) {
                $cases += [pscustomobject]@{
                    CaseId = $d.Name
                    Path   = $d.FullName
                }
            }
        }
    }

    $script:CaseCache[$cacheKey] = $cases
    $script:LastCacheUpdate[$cacheKey] = $now
    return $cases
}

function Get-DfsSubcommands {
    <#
    .SYNOPSIS
        Get all available Dfs subcommands from help output
    #>
    $cmd = Get-DfsCommand
    if (-not $cmd) { return @() }

    $help = Invoke-DfsExec -DfsCommand $cmd -Arguments @('--help') 2>$null
    if (-not $help) { return @() }

    # Parse subcommands from help output
    $commands = @()
    $inCommands = $false
    foreach ($line in $help -split "`n") {
        if ($line -match '^\s*Commands:\s*$') {
            $inCommands = $true
            continue
        }
        if ($inCommands -and $line -match '^\s*$') {
            break
        }
        if ($inCommands -and $line -match '^\s+(\w[\w-]*)\s+') {
            $commands += $matches[1]
        }
    }
    return $commands
}

# -----------------------------------------------------------------------------
# Tab completion registrations
# -----------------------------------------------------------------------------

# Register argument completer for dfs command
if (Get-Command Register-ArgumentCompleter -ErrorAction SilentlyContinue) {
    Register-ArgumentCompleter -Native -CommandName dfs -ScriptBlock {
        param($wordToComplete, $commandAst, $cursorPosition)

        $cmd = Get-DfsCommand
        if (-not $cmd) { return }

        # Parse the command line
        $tokens = $commandAst.ToString().Split(' ', [StringSplitOptions]::RemoveEmptyEntries)
        if ($tokens.Count -le 1) {
            # Complete top-level commands
            $subcmds = Get-DfsSubcommands
            return $subcmds | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }

        $subcommand = $tokens[1]
        $prevToken = if ($tokens.Count -gt 2) { $tokens[$tokens.Count - 2] } else { '' }

        # Complete based on subcommand and previous token
        $subcommandLower = $subcommand.ToLower()

        if ($subcommandLower -eq 'device') {
            $deviceSubcmds = @('connect', 'info', 'list', 'shell')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'device') {
                return $deviceSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }

            $deviceSub = $tokens[2].ToLower()
            switch ($deviceSub) {
                'info' {
                    if ($prevToken -eq '-s' -or $prevToken -eq '--serial') {
                        $devices = Get-DfsDevices
                        return $devices | Where-Object { $_.serial -like "$wordToComplete*" } |
                            ForEach-Object { [CompletionResult]::new($_.serial, $_.serial, 'ParameterValue', "$($_.model) ($_.serial)") }
                    }
                    return @('-s', '--serial', '--all', '--format') | Where-Object { $_ -like "$wordToComplete*" } |
                        ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
                }
                'shell' {
                    if ($prevToken -eq '-s' -or $prevToken -eq '--serial') {
                        $devices = Get-DfsDevices
                        return $devices | Where-Object { $_.serial -like "$wordToComplete*" } |
                            ForEach-Object { [CompletionResult]::new($_.serial, $_.serial, 'ParameterValue', "$($_.model) ($_.serial)") }
                    }
                    return @('-s', '--serial') | Where-Object { $_ -like "$wordToComplete*" } |
                        ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
                }
                'connect' {
                    # Could complete with known device IPs from config
                }
                default {
                    return @('-s', '--serial', '--format') | Where-Object { $_ -like "$wordToComplete*" } |
                        ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
                }
            }
        }
        elseif ($subcommandLower -eq 'extract') {
            $extractTypes = @('all', 'browser', 'call-logs', 'contacts', 'location', 'media', 'messaging', 'sms')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'extract') {
                return $extractTypes | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }

            # Check for -s/--serial
            if ($prevToken -eq '-s' -or $prevToken -eq '--serial') {
                $devices = Get-DfsDevices
                return $devices | Where-Object { $_.serial -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_.serial, $_.serial, 'ParameterValue', "$($_.model) ($_.serial)") }
            }

            return @('-s', '--serial', '--case-dir', '--output', '--format', '--limit') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
        elseif ($subcommandLower -eq 'forensics') {
            $forensicSubcmds = @('carve', 'correlate', 'decode-protobuf', 'import-aleapp', 'parse', 'recover', 'snapshot', 'sqlite', 'timeline')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'forensics') {
                return $forensicSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'crack') {
            $crackSubcmds = @('pin', 'password', 'password-rules', 'pin-device', 'gesture', 'wifi', 'keystore', 'passkeys')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'crack') {
                return $crackSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'apk') {
            $apkSubcmds = @('analyze', 'decompile', 'permissions', 'scan', 'vulnerability')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'apk') {
                return $apkSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'case') {
            $caseSubcmds = @('artifact', 'artifacts', 'enrich', 'export', 'graph', 'init', 'lineage', 'manifest', 'register', 'summary', 'sync-custody')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'case') {
                return $caseSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }

            $caseSub = $tokens[2].ToLower()
            if ($caseSub -eq 'artifacts') {
                return @('--case-dir', '--query', '--format') | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
            elseif (@('summary', 'graph', 'export', 'manifest', 'lineage') -contains $caseSub) {
                if ($prevToken -eq '--case-dir') {
                    $cases = Get-DfsCases
                    return $cases | Where-Object { $_.Path -like "$wordToComplete*" } |
                        ForEach-Object { [CompletionResult]::new($_.Path, $_.Path, 'ParameterValue', $_.CaseId) }
                }
                return @('--case-dir', '--format', '--output') | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
            elseif ($caseSub -eq 'init') {
                return @('--case-id', '--examiner', '--title', '--output') | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'report') {
            $reportSubcmds = @('certify', 'chain-of-custody', 'compare', 'generate', 'integrity')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'report') {
                return $reportSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }

            if ($prevToken -eq '--case-dir') {
                $cases = Get-DfsCases
                return $cases | Where-Object { $_.Path -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_.Path, $_.Path, 'ParameterValue', $_.CaseId) }
            }

            return @('--case-dir', '--format', '--template', '--output', '--artifacts') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
        elseif ($subcommandLower -eq 'network') {
            $networkSubcmds = @('capture', 'analyze', 'api-discovery')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'network') {
                return $networkSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'security') {
            $securitySubcmds = @('scan', 'selinux', 'bootloader', 'hardware', 'malware', 'owasp')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'security') {
                return $securitySubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'runtime') {
            $runtimeSubcmds = @('builtin-script', 'bypass-root', 'bypass-ssl', 'heap-dump', 'hook', 'memory-search', 'trace')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'runtime') {
                return $runtimeSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'exploit') {
            $exploitSubcmds = @('adb-tcp', 'auto', 'bluetooth', 'hotspot', 'status', 'usb', 'wifi', 'zeroclick')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'exploit') {
                return $exploitSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'intel') {
            $intelSubcmds = @('virustotal', 'reputation', 'ioc', 'cve', 'stix', 'taxii')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'intel') {
                return $intelSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'crypto-wallet') {
            $walletSubcmds = @('wallet')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'crypto-wallet') {
                return $walletSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'ai') {
            $aiSubcmds = @('anomaly', 'train-malware', 'classify-malware', 'predict-password')
            if ($tokens.Count -eq 2 -or $prevToken -eq 'ai') {
                return $aiSubcmds | Where-Object { $_ -like "$wordToComplete*" } |
                    ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
            }
        }
        elseif ($subcommandLower -eq 'config') {
            return @('--show', '--edit', '--reset', '--path') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
        elseif ($subcommandLower -eq 'completion') {
            return @('bash', 'zsh', 'fish', 'pwsh', 'powershell') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
        elseif (@('health', 'doctor', 'features', 'plugins', 'interactive', 'actions') -contains $subcommandLower) {
            # These commands have limited options
            return @('--help', '--format') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
        else {
            # Generic option completion
            return @('--help', '--version', '--config', '--cli', '--headless') | Where-Object { $_ -like "$wordToComplete*" } |
                ForEach-Object { [CompletionResult]::new($_, $_, 'ParameterValue', $_) }
        }
    }
}

# -----------------------------------------------------------------------------
# Helper wrapper functions
# -----------------------------------------------------------------------------

function Invoke-Dfs {
    <#
    .SYNOPSIS
        Run Dfs with arguments (passthrough wrapper)
    .PARAMETER Arguments
        Arguments to pass to dfs
    #>
    param(
        [string[]]$Arguments
    )

    $cmd = Get-DfsCommand
    if (-not $cmd) {
        Write-Error "Dfs not found. Install with: pip install dfs"
        return
    }

    Invoke-DfsExec -DfsCommand $cmd -Arguments $Arguments
}

function Get-DfsDevice {
    <#
    .SYNOPSIS
        Get connected ADB devices as PowerShell objects
    #>
    Get-DfsDevices | ForEach-Object {
        [pscustomobject]@{
            Serial      = $_.serial
            AdbState    = $_.adb_state
            DfsState = $_.state.value
            Model       = $_.model
            Device      = $_.device
            TransportId = $_.transport_id
        }
    }
}

function Get-DfsCase {
    <#
    .SYNOPSIS
        Get Dfs case directories
    #>
    Get-DfsCases | ForEach-Object {
        [pscustomobject]@{
            CaseId = $_.CaseId
            Path   = $_.Path
        }
    }
}

function New-DfsCase {
    <#
    .SYNOPSIS
        Initialize a new Dfs case
    .PARAMETER CaseId
        Unique case identifier
    .PARAMETER Examiner
        Examiner name
    .PARAMETER Title
        Case title
    .PARAMETER OutputPath
        Output directory path
    #>
    param(
        [Parameter(Mandatory)]
        [string]$CaseId,
        [Parameter(Mandatory)]
        [string]$Examiner,
        [Parameter(Mandatory)]
        [string]$Title,
        [Parameter(Mandatory)]
        [string]$OutputPath
    )

    Invoke-Dfs @("case", "init", "--case-id", $CaseId, "--examiner", $Examiner, "--title", $Title, "--output", $OutputPath)
}

function Start-DfsExtraction {
    <#
    .SYNOPSIS
        Extract data from a device
    .PARAMETER Type
        Extraction type (sms, contacts, call-logs, browser, media, all, etc.)
    .PARAMETER Serial
        Device serial number
    .PARAMETER CaseDir
        Case directory for evidence storage
    .PARAMETER Limit
        Maximum records to extract
    #>
    param(
        [Parameter(Mandatory)]
        [ValidateSet('sms', 'contacts', 'call-logs', 'browser', 'media', 'location', 'all', 'messaging', 'signal', 'whatsapp', 'telegram')]
        [string]$Type,
        [Parameter(Mandatory)]
        [string]$Serial,
        [string]$CaseDir,
        [int]$Limit = 1000
    )

    $args = @("extract", $Type, "-s", $Serial, "--limit", $Limit)
    if ($CaseDir) { $args += "--case-dir", $CaseDir }
    Invoke-Dfs $args
}

function Start-DfsSnapshot {
    <#
    .SYNOPSIS
        Create a forensic snapshot of device paths
    .PARAMETER Serial
        Device serial number
    .PARAMETER Path
        Device path to snapshot (e.g., /data/system)
    .PARAMETER CaseDir
        Case directory for evidence storage
    #>
    param(
        [Parameter(Mandatory)]
        [string]$Serial,
        [Parameter(Mandatory)]
        [string]$Path,
        [string]$CaseDir
    )

    $args = @("forensics", "snapshot", "-s", $Serial, "--path", $Path)
    if ($CaseDir) { $args += "--case-dir", $CaseDir }
    Invoke-Dfs $args
}

function Get-DfsTimeline {
    <#
    .SYNOPSIS
        Build a forensic timeline from evidence files
    .PARAMETER SmsFile
        Path to SMS JSON evidence
    .PARAMETER CallLogsFile
        Path to call logs JSON evidence
    .PARAMETER CaseDir
        Case directory
    #>
    param(
        [string]$SmsFile,
        [string]$CallLogsFile,
        [string]$CaseDir
    )

    $args = @("forensics", "timeline")
    if ($SmsFile) { $args += "--sms", $SmsFile }
    if ($CallLogsFile) { $args += "--call-logs", $CallLogsFile }
    if ($CaseDir) { $args += "--case-dir", $CaseDir }
    Invoke-Dfs $args
}

function New-DfsReport {
    <#
    .SYNOPSIS
        Generate a forensic report
    .PARAMETER CaseDir
        Case directory
    .PARAMETER Format
        Output format (html, json, csv, pdf)
    .PARAMETER Template
        Report template (technical, executive, timeline)
    .PARAMETER Output
        Output file path
    #>
    param(
        [Parameter(Mandatory)]
        [string]$CaseDir,
        [ValidateSet('html', 'json', 'csv', 'pdf')]
        [string]$Format = 'html',
        [ValidateSet('technical', 'executive', 'timeline')]
        [string]$Template = 'technical',
        [string]$Output
    )

    $args = @("report", "generate", "--case-dir", $CaseDir, "--format", $Format, "--template", $Template)
    if ($Output) { $args += "--output", $Output }
    Invoke-Dfs $args
}

# -----------------------------------------------------------------------------
# Module initialization
# -----------------------------------------------------------------------------

# Export functions
Export-ModuleMember -Function @(
    'Invoke-Dfs',
    'Get-DfsDevice',
    'Get-DfsCase',
    'New-DfsCase',
    'Start-DfsExtraction',
    'Start-DfsSnapshot',
    'Get-DfsTimeline',
    'New-DfsReport'
)

# Export variables (none)

Write-Verbose "Dfs PowerShell module loaded. Tab completion enabled for 'dfs' command."