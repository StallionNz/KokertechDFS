<#
.SYNOPSIS
    Install Dfs PowerShell module and tab completion.

.DESCRIPTION
    This script installs the Dfs PowerShell module (Dfs.psm1) to your
    PowerShell modules directory and registers tab completion for the 'dfs' command.

    It supports both Windows PowerShell 5.1 and PowerShell 7+ (pwsh).

.PARAMETER Scope
    Installation scope: 'CurrentUser' (default) or 'AllUsers' (requires admin).

.PARAMETER Shell
    Target shell: 'pwsh' (PowerShell 7+), 'powershell' (Windows PowerShell 5.1), or 'auto' (default).

.PARAMETER Force
    Overwrite existing installation without prompting.

.PARAMETER SkipProfile
    Don't add module import to PowerShell profile.

.EXAMPLE
    .\scripts\Install-DfsModule.ps1

.EXAMPLE
    .\scripts\Install-DfsModule.ps1 -Scope AllUsers -Shell pwsh -Force

.NOTES
    Run from the Dfs repository root, or after installing Dfs via pip.
#>

[CmdletBinding()]
param(
    [Parameter()]
    [ValidateSet('CurrentUser', 'AllUsers')]
    [string]$Scope = 'CurrentUser',

    [Parameter()]
    [ValidateSet('pwsh', 'powershell', 'auto')]
    [string]$Shell = 'auto',

    [Parameter()]
    [switch]$Force,

    [Parameter()]
    [switch]$SkipProfile
)

# Determine target shell
if ($Shell -eq 'auto') {
    if (Get-Command pwsh -ErrorAction SilentlyContinue) {
        $Shell = 'pwsh'
        Write-Host "Auto-detected: PowerShell 7+ (pwsh)" -ForegroundColor Cyan
    } elseif (Get-Command powershell -ErrorAction SilentlyContinue) {
        $Shell = 'powershell'
        Write-Host "Auto-detected: Windows PowerShell 5.1" -ForegroundColor Cyan
    } else {
        Write-Error "Neither pwsh nor powershell found on PATH."
        exit 1
    }
}

# Find source module path (repository scripts directory)
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Split-Path -Parent $scriptDir
$sourceModule = Join-Path $scriptDir 'Dfs.psm1'
$sourceManifest = Join-Path $scriptDir 'Dfs.psd1'

if (-not (Test-Path $sourceModule)) {
    Write-Error "Module source not found: $sourceModule"
    Write-Error "Run this script from the Dfs repository root."
    exit 1
}

# Determine module destination path
$moduleName = 'Dfs'
if ($Scope -eq 'AllUsers') {
    $destPath = if ($Shell -eq 'pwsh') {
        "$env:ProgramFiles\PowerShell\Modules\$moduleName"
    } else {
        "$env:SystemRoot\System32\WindowsPowerShell\v1.0\Modules\$moduleName"
    }
} else {
    $destPath = if ($Shell -eq 'pwsh') {
        "$env:USERPROFILE\Documents\PowerShell\Modules\$moduleName"
    } else {
        "$env:USERPROFILE\Documents\WindowsPowerShell\Modules\$moduleName"
    }
}

# Create destination directory
if (-not (Test-Path $destPath)) {
    New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    Write-Host "Created module directory: $destPath" -ForegroundColor Green
} elseif (Test-Path (Join-Path $destPath 'Dfs.psm1') -and -not $Force) {
    Write-Warning "Module already installed at $destPath. Use -Force to overwrite."
    exit 0
}

# Copy module files
Copy-Item $sourceModule -Destination $destPath -Force
Copy-Item $sourceManifest -Destination $destPath -Force
Write-Host "Installed Dfs module to: $destPath" -ForegroundColor Green

# Verify module loads
$module = Get-Module -ListAvailable -Name $moduleName | Where-Object { $_.Path -like "$destPath*" } | Select-Object -First 1
if ($module) {
    Write-Host "Module verified: $($module.Version) at $($module.Path)" -ForegroundColor Green
} else {
    Write-Warning "Module installed but not discoverable. Check PSModulePath."
}

# Generate and register completion script
Write-Host "Generating tab completion script..." -ForegroundColor Cyan
$dfsCmd = if (Get-Command dfs -ErrorAction SilentlyContinue) {
    'dfs'
} else {
    'python -m dfs'
}

$completionScript = & $dfsCmd completion $Shell 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Failed to generate completion script: $completionScript"
    Write-Warning "Make sure Dfs is installed: pip install dfs"
    Write-Warning "And click-pwsh is available: pip install click-pwsh"
} else {
    # Determine profile path
    $profilePath = switch ($Shell) {
        'pwsh' {
            if ($IsLinux -or $IsMacOS) {
                "$env:HOME/.config/powershell/Microsoft.PowerShell_profile.ps1"
            } else {
                "$env:USERPROFILE\Documents\PowerShell\Microsoft.PowerShell_profile.ps1"
            }
        }
        'powershell' {
            if ($IsLinux -or $IsMacOS) {
                "$env:HOME/.config/powershell/Microsoft.PowerShell_profile.ps1"
            } else {
                "$env:USERPROFILE\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1"
            }
        }
    }

    if (-not $SkipProfile) {
        $marker = "# Dfs PowerShell completion"
        $profileDir = Split-Path $profilePath -Parent
        if (-not (Test-Path $profileDir)) {
            New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
        }

        $existing = if (Test-Path $profilePath) { Get-Content $profilePath -Raw } else { "" }

        if ($existing -match [regex]::Escape($marker) -and -not $Force) {
            Write-Host "Completion already in profile. Use -Force to update." -ForegroundColor Yellow
        } else {
            # Remove any existing Dfs completion block
            $cleaned = $existing -replace "(?s)# Dfs PowerShell completion.*?Register-ArgumentCompleter.*?`n", ""
            
            $block = @"
$marker
$completionScript

# Import Dfs module for helper functions (Get-DfsDevice, etc.)
Import-Module Dfs -ErrorAction SilentlyContinue
"@

            Add-Content -Path $profilePath -Value $block -Force
            Write-Host "Added completion to profile: $profilePath" -ForegroundColor Green
        }
    } else {
        Write-Host "Skipping profile modification (-SkipProfile specified)." -ForegroundColor Yellow
        Write-Host "To manually enable completion, add this to your profile:" -ForegroundColor Cyan
        Write-Host $completionScript
    }
}

# Final instructions
Write-Host @"
============================================================
Dfs PowerShell module installed successfully!

Next steps:
1. Restart your PowerShell session (or run: . \$PROFILE)
2. Type 'dfs ' and press Tab to see completions

Try these:
  dfs <Tab>                    # Subcommands
  dfs device <Tab>             # Device subcommands
  dfs device info -s <Tab>     # Device serials
  dfs case init --case-dir <Tab>  # Case directories
  dfs extract <Tab>            # Extraction types
  dfs completion <Tab>         # Shell options

Module functions available after import:
  Get-DfsDevice       # Get connected ADB devices
  New-DfsCase         # Initialize a new case
  Start-DfsExtraction # Extract data from device
  Start-DfsSnapshot   # Forensic snapshot
  Get-DfsTimeline     # Build timeline
  New-DfsReport       # Generate report

============================================================
"@ -ForegroundColor Cyan