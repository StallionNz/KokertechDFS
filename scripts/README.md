# Dfs PowerShell Support

This directory contains PowerShell module and scripts for Dfs tab completion and workflow helpers.

## Files

| File | Description |
|------|-------------|
| `Dfs.psm1` | Main PowerShell module with advanced tab completion |
| `Dfs.psd1` | Module manifest |
| `install-pwsh-completion.ps1` | Interactive installation script |
| `Install-DfsModule.ps1` | Module installer with profile integration |
| `BluetoothHealthReport.ps1` | Read-only host Bluetooth health report (radio state, driver version, BTHUSB events) |

## Quick Start

### Option 1: Install Module (Recommended - Full Completion)

```powershell
# From the Dfs repository root
.\scripts\Install-DfsModule.ps1

# Or for system-wide install (requires admin)
.\scripts\Install-DfsModule.ps1 -Scope AllUsers
```

This installs the module and adds completion to your PowerShell profile.

### Option 2: Simple Completion Script

```powershell
# Generate completion script and add to profile
dfs completion pwsh | Out-String | Invoke-Expression

# Or add permanently to profile
dfs completion pwsh >> $PROFILE
```

### Option 3: Use the Install Script

```powershell
.\scripts\install-pwsh-completion.ps1
```

### Host Bluetooth Diagnostics

`BluetoothHealthReport.ps1` checks whether a Bluetooth fault is a driver problem or a
radio that is not enumerating. It logs the Bluetooth Support Service state, system
radio state, Fast Startup, bound driver and driver-store versions, recent `BTHUSB`
events, and USB "Device Descriptor Request Failed" ports. It is read-only and needs
no elevation.

```powershell
# Writes a timestamped log to %LOCALAPPDATA%\BluetoothHealth
.\scripts\BluetoothHealthReport.ps1

# Custom lookback and log path
.\scripts\BluetoothHealthReport.ps1 -Days 30 -OutputPath .\bt-health.log
```

Exit codes: `0` healthy, `1` degraded, `2` no Bluetooth radio present.

## Features

### Module (`Dfs.psm1`) - Advanced Completion

The module provides **context-aware tab completion** for:

| Context | Completes |
|---------|-----------|
| `dfs <TAB>` | All subcommands (device, extract, forensics, crack, etc.) |
| `dfs device info -s <TAB>` | Connected ADB device serials with model names |
| `dfs extract <TAB>` | Extraction types (sms, contacts, call-logs, browser, etc.) |
| `dfs case summary --case-dir <TAB>` | Existing case directories with Case IDs |
| `dfs report generate --case-dir <TAB>` | Case directories |
| `dfs crack <TAB>` | Crack subcommands (pin, password, gesture, wifi, etc.) |
| `dfs apk <TAB>` | APK analysis subcommands |
| `dfs exploit <TAB>` | Exploit framework subcommands |

### Helper Functions

| Function | Description |
|----------|-------------|
| `Get-DfsDevice` | Get connected devices as PowerShell objects |
| `Get-DfsCase` | Get existing case directories |
| `New-DfsCase` | Initialize a new case |
| `Start-DfsExtraction` | Extract data from device |
| `Start-DfsSnapshot` | Create forensic snapshot |
| `Get-DfsTimeline` | Build forensic timeline |
| `New-DfsReport` | Generate report |

### Example Usage

```powershell
# Load module
Import-Module Dfs

# List devices with tab completion
Get-DfsDevice

# Extract SMS with device serial tab completion
Start-DfsExtraction -Type sms -Serial <TAB> -CaseDir .\cases\CASE-001

# Create case
New-DfsCase -CaseId "CASE-001" -Examiner "J. Doe" -Title "Phone investigation" -OutputPath .\cases\CASE-001

# Generate report
New-DfsReport -CaseDir .\cases\CASE-001 -Format html -Template technical
```

## Requirements

- PowerShell 5.1+ (Windows PowerShell) or PowerShell 7+ (pwsh)
- Dfs installed (`pip install dfs`)
- `click-pwsh` for PowerShell completion (`pip install click-pwsh`)

## Installation Notes

### Windows PowerShell 5.1
```powershell
# Module installs to: $HOME\Documents\WindowsPowerShell\Modules\Dfs
# Profile: $HOME\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1
```

### PowerShell 7+ (pwsh)
```powershell
# Module installs to: $HOME\Documents\PowerShell\Modules\Dfs
# Profile: $HOME\Documents\PowerShell\Microsoft.PowerShell_profile.ps1
```

### Linux/macOS (pwsh)
```powershell
# Module installs to: $HOME/.local/share/powershell/Modules/Dfs
# Profile: $HOME/.config/powershell/Microsoft.PowerShell_profile.ps1
```

## Troubleshooting

### Completion not working?
1. Ensure `click-pwsh` is installed: `pip install click-pwsh`
2. Restart PowerShell or run `. $PROFILE`
3. Check module loaded: `Get-Module Dfs`

### Dfs command not found?
```powershell
# Install via pip
pip install dfs

# Or install with PowerShell extras
pip install dfs[pwsh]
```

### Module not loading?
```powershell
# Check module path
$env:PSModulePath -split ';'

# Import manually
Import-Module "~\Documents\PowerShell\Modules\Dfs\Dfs.psm1"
```

## Development

To test changes without reinstalling:

```powershell
# Import directly from repo
Import-Module .\scripts\Dfs.psm1 -Force
```

## License

GPL-3.0-only - same as Dfs core.