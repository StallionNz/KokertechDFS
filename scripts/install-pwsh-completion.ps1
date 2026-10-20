<#
.SYNOPSIS
    Install Dfs PowerShell tab completion.

.DESCRIPTION
    This script sets up PowerShell tab completion for Dfs CLI commands.
    It generates the completion script and adds it to your PowerShell profile.

.PARAMETER Shell
    PowerShell edition to install for: 'pwsh' (PowerShell 7+) or 'powershell' (Windows PowerShell 5.1).
    Defaults to 'pwsh' if available, otherwise 'powershell'.

.PARAMETER Force
    Overwrite existing completion registration without prompting.

.EXAMPLE
    .\scripts\install-pwsh-completion.ps1

.EXAMPLE
    .\scripts\install-pwsh-completion.ps1 -Shell pwsh -Force

.NOTES
    Requires Dfs to be installed and click-pwsh available.
    Run from the Dfs repository root or after installing Dfs via pip.
#>

[CmdletBinding()]
param(
    [Parameter()]
    [ValidateSet('pwsh', 'powershell')]
    [string]$Shell = 'auto',

    [Parameter()]
    [switch]$Force
)

# Determine which shell to target
if ($Shell -eq 'auto') {
    if (Get-Command pwsh -ErrorAction SilentlyContinue) {
        $Shell = 'pwsh'
    } elseif (Get-Command powershell -ErrorAction SilentlyContinue) {
        $Shell = 'powershell'
    } else {
        Write-Error "Neither pwsh (PowerShell 7+) nor powershell (Windows PowerShell) found."
        exit 1
    }
}

# Find dfs command
$dfsCmd = if (Get-Command dfs -ErrorAction SilentlyContinue) {
    'dfs'
} elseif (Get-Command 'python' -ErrorAction SilentlyContinue) {
    'python -m dfs'
} else {
    Write-Error "Dfs not found. Install it first: pip install dfs"
    exit 1
}

# Generate completion script
Write-Host "Generating PowerShell completion script..." -ForegroundColor Cyan
$completionScript = & $dfsCmd completion $Shell 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to generate completion script: $completionScript"
    exit 1
}

# Determine profile path
$profilePath = switch ($Shell) {
    'pwsh' {
        if ($IsLinux -or $IsMacOS) {
            "$HOME/.config/powershell/Microsoft.PowerShell_profile.ps1"
        } else {
            "$HOME\Documents\PowerShell\Microsoft.PowerShell_profile.ps1"
        }
    }
    'powershell' {
        if ($IsLinux -or $IsMacOS) {
            "$HOME/.config/powershell/Microsoft.PowerShell_profile.ps1"
        } else {
            "$HOME\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1"
        }
    }
}

# Create profile directory if needed
$profileDir = Split-Path $profilePath -Parent
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
    Write-Host "Created profile directory: $profileDir" -ForegroundColor Green
}

# Check if completion already exists in profile
$marker = "# Dfs PowerShell completion"
$existing = if (Test-Path $profilePath) { Get-Content $profilePath -Raw } else { "" }

if ($existing -match [regex]::Escape($marker) -and -not $Force) {
    Write-Warning "Dfs completion already installed in profile. Use -Force to overwrite."
    exit 0
}

# Append completion script to profile
$block = @"
$marker
$completionScript
"@

if (Test-Path $profilePath) {
    $content = Get-Content $profilePath -Raw
    # Remove any existing Dfs completion block
    $content = $content -replace "(?s)# Dfs PowerShell completion.*?Register-ArgumentCompleter.*?`n`n", ""
    Set-Content -Path $profilePath -Value ($content.TrimEnd() + "`n`n" + $block)
} else {
    Set-Content -Path $profilePath -Value $block
}

Write-Host "Dfs PowerShell completion installed successfully!" -ForegroundColor Green
Write-Host "Profile updated: $profilePath" -ForegroundColor Cyan
Write-Host ""
Write-Host "To activate completion in your current session, run:" -ForegroundColor Yellow
Write-Host "  . \$PROFILE" -ForegroundColor Cyan
Write-Host ""
Write-Host "Or restart your PowerShell session." -ForegroundColor Yellow