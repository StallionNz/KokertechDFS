<#
.SYNOPSIS
    Report Bluetooth health on a Dell Precision 3520 (or any Windows host).

.DESCRIPTION
    Collects and logs the evidence needed to tell a driver problem apart from a
    radio that is not enumerating:

      * Radio state     - Bluetooth Support Service, system radio state
                          (airplane mode), Fast Startup, present radios.
      * Driver version  - driver bound to the radio, plus every Bluetooth
                          driver package in the driver store.
      * BTHUSB events   - adapter timeouts and failures from the System log.
      * Enumeration     - USB devices stuck on "Device Descriptor Request
                          Failed", and whether they sit on a port that
                          previously hosted the Bluetooth adapter.

    Console output is mirrored to a timestamped log file.

    Exit codes: 0 = healthy, 1 = degraded, 2 = no Bluetooth radio present.

.PARAMETER Days
    How many days of BTHUSB events to include. Defaults to 7.

.PARAMETER OutputPath
    Log file to write. Defaults to
    %LOCALAPPDATA%\BluetoothHealth\BluetoothHealth-<timestamp>.log

.EXAMPLE
    .\scripts\BluetoothHealthReport.ps1

.EXAMPLE
    .\scripts\BluetoothHealthReport.ps1 -Days 30 -OutputPath .\bt-health.log

.NOTES
    Read-only: no services, drivers or devices are changed. Runs without
    elevation; driver-store enumeration uses pnputil, which does not need it.
    Driver-package parsing expects an English Windows pnputil (Class Name /
    Original Name labels).
#>

#Requires -Version 5.1

[CmdletBinding()]
param(
    [Parameter()]
    [ValidateRange(1, 365)]
    [int]$Days = 7,

    [Parameter()]
    [string]$OutputPath
)

$script:Report = New-Object 'System.Collections.Generic.List[string]'
$script:SectionNumber = 1
try { $script:UseColor = -not [Console]::IsOutputRedirected } catch { $script:UseColor = $false }

function Write-Report {
    param(
        [AllowEmptyString()][string]$Text = '',
        [string]$Color
    )
    $script:Report.Add($Text)
    if ($script:UseColor -and $Color) {
        Write-Host $Text -ForegroundColor $Color
    } else {
        Write-Host $Text
    }
}

function Write-Section {
    param([string]$Title)
    Write-Report ''
    Write-Report ("{0}. {1}" -f $script:SectionNumber, $Title) -Color Cyan
    $script:SectionNumber++
}

function Get-InstancePortKey {
    param([string]$InstanceId)
    if ($InstanceId -and $InstanceId -match '\\([^\\]+)$') { return $matches[1] }
    return $null
}

function Get-BluetoothDriverPackages {
    # Returns Ok/Error/Packages so "could not read" is never confused with
    # "no packages installed".
    if (-not (Get-Command pnputil.exe -ErrorAction SilentlyContinue)) {
        return [pscustomobject]@{ Ok = $false; Error = 'pnputil.exe not found'; Packages = @() }
    }
    try {
        $raw = & pnputil.exe /enum-drivers 2>$null
        if ($LASTEXITCODE -ne 0) {
            return [pscustomobject]@{ Ok = $false; Error = "pnputil exited with $LASTEXITCODE"; Packages = @() }
        }
    } catch {
        return [pscustomobject]@{ Ok = $false; Error = $_.Exception.Message; Packages = @() }
    }
    if (-not $raw) {
        return [pscustomobject]@{ Ok = $true; Error = $null; Packages = @() }
    }

    $packages = New-Object 'System.Collections.Generic.List[object]'
    foreach ($block in [regex]::Split(($raw -join "`n"), '(?:\r?\n){2,}')) {
        $fields = @{}
        foreach ($line in [regex]::Split($block, '\r?\n')) {
            if ($line -match '^\s*([A-Za-z][A-Za-z ]*?)\s*:\s*(.*?)\s*$') {
                $fields[$matches[1]] = $matches[2]
            }
        }
        if ($fields['Class Name'] -ne 'Bluetooth') { continue }

        $version = $null
        $dateText = $null
        if ($fields['Driver Version'] -match '^(?<d>\S+)\s+(?<v>.+)$') {
            $dateText = $matches['d']
            $version = $matches['v']
        }
        $sortDate = [datetime]::MinValue
        foreach ($format in @('MM/dd/yyyy', 'M/d/yyyy', 'dd/MM/yyyy', 'yyyy-MM-dd')) {
            try {
                $sortDate = [datetime]::ParseExact($dateText, $format, [Globalization.CultureInfo]::InvariantCulture)
                break
            } catch { }
        }
        $packages.Add([pscustomobject]@{
            PublishedName = $fields['Published Name']
            OriginalName  = $fields['Original Name']
            Provider      = $fields['Provider Name']
            Version       = $version
            Date          = $dateText
            SortDate      = $sortDate
        })
    }

    $sorted = @($packages | Sort-Object -Property SortDate -Descending)
    return [pscustomobject]@{ Ok = $true; Error = $null; Packages = $sorted }
}

function Get-BthUsbEvents {
    param([int]$LookbackDays)
    $filter = @{
        LogName      = 'System'
        ProviderName = 'BTHUSB'
        StartTime    = (Get-Date).AddDays(-$LookbackDays)
    }
    try {
        $events = @(Get-WinEvent -FilterHashtable $filter -ErrorAction Stop)
        return [pscustomobject]@{ Ok = $true; Error = $null; Events = $events }
    } catch {
        if ($_.Exception.Message -match 'No events were found') {
            return [pscustomobject]@{ Ok = $true; Error = $null; Events = @() }
        }
        return [pscustomobject]@{ Ok = $false; Error = $_.Exception.Message; Events = @() }
    }
}

function Get-BluetoothOutput {
    # Each probe is isolated so one failure is reported, not silently dropped.
    $state = @{ Ok = $false; Error = 'probe not run'; Service = $null; RadioState = $null; FastStartup = $null }
    try {
        $service = Get-Service -Name 'bthserv' -ErrorAction SilentlyContinue
        $radioState = $null
        try {
            $radioState = [Microsoft.Win32.Registry]::GetValue(
                'HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\RadioManagement\SystemRadioState', '', $null)
        } catch { }
        $fastStartup = $null
        try {
            $power = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -ErrorAction Stop
            $fastStartup = [int]$power.HiberbootEnabled
        } catch { }
        $state = @{ Ok = $true; Error = $null; Service = $service; RadioState = $radioState; FastStartup = $fastStartup }
    } catch {
        $state = @{ Ok = $false; Error = $_.Exception.Message; Service = $null; RadioState = $null; FastStartup = $null }
    }

    $presentBt = @()
    $allBt = @()
    $btError = $null
    try {
        # Filter in PowerShell: Get-PnpDevice -Class throws when no device of
        # that class exists, and "no radio" must read as empty, not as a
        # failed probe.
        $presentBt = @(Get-PnpDevice -PresentOnly -ErrorAction Stop |
            Where-Object { $_.Class -eq 'Bluetooth' })
        $allBt = @(Get-PnpDevice -ErrorAction Stop |
            Where-Object { $_.Class -eq 'Bluetooth' })
    } catch {
        $btError = $_.Exception.Message
    }

    return [pscustomobject]@{
        State        = $state
        PresentBt    = $presentBt
        AllBt        = $allBt
        BluetoothErr = $btError
    }
}

# ---------------------------------------------------------------- collect ----

$os = $null
$computer = $null
$bios = $null
try { $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop } catch { }
try { $computer = Get-CimInstance Win32_ComputerSystem -ErrorAction Stop } catch { }
try { $bios = Get-CimInstance Win32_BIOS -ErrorAction Stop } catch { }

$elevated = 'unknown'
try {
    $elevated = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
} catch { }

$probe = Get-BluetoothOutput
$driverStore = Get-BluetoothDriverPackages

$boundDrivers = @()
$boundDriverError = $null
try {
    $boundDrivers = @(Get-CimInstance Win32_PnPSignedDriver -ErrorAction Stop |
        Where-Object { $_.DeviceClass -eq 'BLUETOOTH' })
} catch {
    $boundDriverError = $_.Exception.Message
}

$eventResult = Get-BthUsbEvents -LookbackDays $Days

$presentErrors = @()
try {
    $presentErrors = @(Get-PnpDevice -PresentOnly -ErrorAction Stop |
        Where-Object { $_.Status -eq 'Error' -or $_.Status -eq 'Degraded' })
} catch { }

$descriptorFailures = @($presentErrors | Where-Object {
        $_.FriendlyName -match 'Device Descriptor Request Failed' -or
        $_.InstanceId -like 'USB\VID_0000&PID_0002*'
    })

$lastKnownPorts = New-Object 'System.Collections.Generic.List[string]'
foreach ($device in $probe.AllBt) {
    if ($device.InstanceId -match '^(USB|PCI)\\') {
        $key = Get-InstancePortKey -InstanceId $device.InstanceId
        if ($key -and -not $lastKnownPorts.Contains($key)) { $lastKnownPorts.Add($key) }
    }
}

$radio = @($probe.PresentBt | Where-Object { $_.InstanceId -match '^(USB|PCI)\\' }) | Select-Object -First 1
$isPrecision3520 = ($computer -and $computer.Model -match 'Precision 3520')

# ----------------------------------------------------------------- report ----

$line = '=' * 72
Write-Report $line
Write-Report 'Bluetooth Health Report'
Write-Report $line
Write-Report ("Generated        : {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Report ("Computer         : {0}" -f $env:COMPUTERNAME)
if ($computer) {
    Write-Report ("Model            : {0} {1}" -f $computer.Manufacturer, $computer.Model)
} else {
    Write-Report 'Model            : unavailable'
}
if ($os) {
    Write-Report ("OS               : {0} (build {1})" -f $os.Caption, $os.BuildNumber)
}
if ($bios) {
    Write-Report ("BIOS             : {0} ({1:d})" -f $bios.SMBIOSBIOSVersion, $bios.ReleaseDate)
}
Write-Report ("Elevated         : {0}" -f $(if ($elevated -eq $true) { 'yes' } else { 'no' }))

# --- 1. Radio state ---
Write-Section 'Radio state'
$state = $probe.State
if ($state.Ok) {
    if ($state.Service) {
        Write-Report ("  bthserv        : {0} (start type: {1})" -f $state.Service.Status, $state.Service.StartType)
    } else {
        Write-Report '  bthserv        : NOT INSTALLED' -Color Red
    }
    switch ($state.RadioState) {
        0 { Write-Report '  System radios  : on' }
        1 { Write-Report '  System radios  : OFF (airplane mode / all radios disabled)' -Color Yellow }
        default {
            if ($null -eq $state.RadioState) {
                Write-Report '  System radios  : unknown (registry value missing)'
            } else {
                Write-Report ("  System radios  : unrecognised value {0}" -f $state.RadioState)
            }
        }
    }
    switch ($state.FastStartup) {
        1 { Write-Report '  Fast Startup   : enabled (shutdown does not power-cycle USB controllers)' }
        0 { Write-Report '  Fast Startup   : disabled' }
        default { Write-Report '  Fast Startup   : unknown' }
    }
} else {
    Write-Report ("  [FAILED] could not read radio state: {0}" -f $state.Error) -Color Red
}

if ($probe.BluetoothErr) {
    Write-Report ("  [FAILED] device enumeration: {0}" -f $probe.BluetoothErr) -Color Red
}

if ($radio) {
    Write-Report ("  Radio adapter  : {0}" -f $radio.FriendlyName)
    Write-Report ("                   {0}  [{1}]" -f $radio.InstanceId, $radio.Status)
    Write-Report ("  Present BT devs: {0}" -f $probe.PresentBt.Count)
} else {
    Write-Report '  Radio adapter  : NONE PRESENT' -Color Red
    Write-Report ("  Present BT devs: {0}" -f $probe.PresentBt.Count)
}

# --- 2. Driver version ---
Write-Section 'Driver version'
if ($boundDrivers.Count -gt 0) {
    Write-Report ("  Bound drivers  : {0}" -f $boundDrivers.Count)
    foreach ($driver in $boundDrivers) {
        Write-Report ("    {0}  {1}  (INF {2})" -f $driver.DeviceName, $driver.DriverVersion, $driver.InfName)
    }
} else {
    Write-Report '  Bound drivers  : none'
    if ($boundDriverError) {
        Write-Report ("    [FAILED] {0}" -f $boundDriverError) -Color Red
    } else {
        Write-Report '    (no Bluetooth device is enumerating, so no driver can bind)'
    }
}

if (-not $driverStore.Ok) {
    Write-Report ("  Driver store   : [FAILED] {0}" -f $driverStore.Error) -Color Red
} elseif ($driverStore.Packages.Count -eq 0) {
    Write-Report '  Driver store   : no Bluetooth driver packages installed' -Color Yellow
} else {
    Write-Report ("  Driver store   : {0} Bluetooth package(s), newest first" -f $driverStore.Packages.Count)
    $shown = @($driverStore.Packages | Select-Object -First 5)
    foreach ($package in $shown) {
        Write-Report ("    {0}  {1}  {2}  {3}/{4}" -f
            $package.OriginalName, $package.Version, $package.Date, $package.Provider, $package.PublishedName)
    }
    if ($driverStore.Packages.Count -gt $shown.Count) {
        Write-Report ("    ... {0} more" -f ($driverStore.Packages.Count - $shown.Count))
    }
}

# --- 3. BTHUSB events ---
Write-Section ("BTHUSB events (last {0} day(s))" -f $Days)
if (-not $eventResult.Ok) {
    Write-Report ("  [FAILED] could not read System log: {0}" -f $eventResult.Error) -Color Red
} elseif ($eventResult.Events.Count -eq 0) {
    Write-Report '  none'
} else {
    Write-Report ("  {0} event(s)" -f $eventResult.Events.Count)
    foreach ($event in $eventResult.Events) {
        $message = ($event.Message -replace '\s+', ' ').Trim()
        if ($message.Length -gt 200) { $message = $message.Substring(0, 197) + '...' }
        Write-Report ("  {0}  {1,-7} {2,-3}  {3}" -f
            $event.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $event.LevelDisplayName, $event.Id, $message)
    }
}

# --- 4. Enumeration faults ---
Write-Section 'USB enumeration faults'
if ($descriptorFailures.Count -eq 0) {
    Write-Report '  none'
} else {
    foreach ($device in $descriptorFailures) {
        Write-Report ("  [!!] {0}" -f $device.FriendlyName) -Color Red
        Write-Report ("       {0}  (problem: {1})" -f $device.InstanceId, $device.Problem)
        $port = Get-InstancePortKey -InstanceId $device.InstanceId
        if ($port -and $lastKnownPorts.Contains($port)) {
            Write-Report ("       port {0} matches a previously known Bluetooth adapter port" -f $port) -Color Yellow
        }
    }
}
$otherErrors = @($presentErrors | Where-Object {
        $descriptorFailures -notcontains $_ -and $_.Class -eq 'USB'
    })
foreach ($device in $otherErrors) {
    Write-Report ("  [..] {0}  [{1}]  {2}" -f $device.FriendlyName, $device.Status, $device.Problem)
}

# --- Verdict ---
Write-Report ''
Write-Report $line

$exitCode = 0
$notes = New-Object 'System.Collections.Generic.List[string]'

if ($state.Ok -and (-not $state.Service -or $state.Service.Status -ne 'Running')) {
    $notes.Add('Bluetooth Support Service (bthserv) is not running - start it with: Start-Service bthserv')
    $exitCode = 1
}

if ($radio -and $radio.Status -eq 'OK') {
    Write-Report 'Verdict: HEALTHY - Bluetooth radio present and started.' -Color Green
} elseif ($radio) {
    Write-Report ("Verdict: DEGRADED - radio {0} is present but reports {1}." -f $radio.FriendlyName, $radio.Status) -Color Yellow
    $notes.Add('Restart the adapter (pnputil /restart-device, needs admin) and re-run this report.')
    if ($exitCode -eq 0) { $exitCode = 1 }
} else {
    $exitCode = 2
    if ($descriptorFailures.Count -gt 0) {
        Write-Report 'Verdict: RADIO NOT ENUMERATING - hardware/USB enumeration fault.' -Color Red
        $notes.Add('A USB device reports "Device Descriptor Request Failed" instead of the Bluetooth radio.')
        $notes.Add('Driver reinstall cannot help: there is no device for Windows to bind a driver to.')
        $notes.Add('Do a full cold power cycle: disable Fast Startup, shut down, unplug AC, hold power ~20s.')
        if ($isPrecision3520) {
            $notes.Add('If the radio still does not enumerate, reseat or replace the M.2 2230 WLAN+Bluetooth card.')
        }
    } else {
        Write-Report 'Verdict: NO BLUETOOTH RADIO FOUND.' -Color Yellow
        $notes.Add('Check BIOS wireless-device settings, the radio/airplane switch, and that the WLAN+Bluetooth card is seated.')
    }
}

foreach ($note in $notes) { Write-Report ("  * {0}" -f $note) }
Write-Report $line

# ------------------------------------------------------------------- log -----

if (-not $OutputPath) {
    $logDir = Join-Path $env:LOCALAPPDATA 'BluetoothHealth'
    $OutputPath = Join-Path $logDir ('BluetoothHealth-{0:yyyyMMdd-HHmmss}.log' -f (Get-Date))
}
$parent = Split-Path -Parent $OutputPath
try {
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $script:Report | Set-Content -LiteralPath $OutputPath -Encoding UTF8
    Write-Host ('Log written to : {0}' -f $OutputPath)
} catch {
    Write-Host ('[FAILED] could not write log to {0}: {1}' -f $OutputPath, $_.Exception.Message) -ForegroundColor Red
    $exitCode = 1
}

exit $exitCode
