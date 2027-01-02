@{
    # Module manifest for Dfs PowerShell module
    RootModule        = 'Dfs.psm1'
    ModuleVersion     = '1.4.2'
    GUID              = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
    Author            = 'Dfs Team'
    CompanyName       = 'Dfs'
    Copyright         = '(c) 2025 Dfs. All rights reserved.'
    Description       = 'Advanced PowerShell tab completion and helpers for Dfs Android security toolkit'
    PowerShellVersion = '5.1'
    Tags              = @('android', 'forensics', 'security', 'dfs', 'tab-completion')
    LicenseUri        = 'https://www.gnu.org/licenses/gpl-3.0.html'
    ProjectUri        = 'https://github.com/StallionNz/KokertechDFS'
    ReleaseNotes      = 'Initial release with subcommand, device serial, and case ID completion'

    # No nested modules or required modules (click-pwsh is auto-loaded by completion)
    NestedModules     = @()
    RequiredModules   = @()

    # Functions to export
    FunctionsToExport = @(
        'Invoke-Dfs',
        'Get-LKDevice',
        'Get-LKCase',
        'New-LKCase',
        'Start-LKExtraction',
        'Start-LKSnapshot',
        'Get-LKTimeline',
        'New-LKReport'
    )

    # No cmdlets or variables to export explicitly
    CmdletsToExport   = @()
    VariablesToExport = @()
    AliasesToExport   = @()

    # Private data
    PrivateData = @{
        PSData = @{
            ProjectUri   = 'https://github.com/StallionNz/KokertechDFS'
            LicenseUri   = 'https://www.gnu.org/licenses/gpl-3.0.html'
            ReleaseNotes = 'Initial release with subcommand, device serial, and case ID completion'
            Tags         = @('android', 'forensics', 'security', 'dfs', 'tab-completion')
        }
    }
}