[CmdletBinding(SupportsShouldProcess)]
Param ([Object[]]$Modules)

$Ansible.Changed = $false
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 'Tls12'

$missing = @(
    $Modules | Where-Object {
        $module = $_
        -not (Get-Module -ListAvailable -Name $module.name | Where-Object { $_.Version -eq [Version]$module.version })
    }
)
if (-not $missing) { return }

$Ansible.Changed = $true
if (-not $PSCmdlet.ShouldProcess(($missing.name -join ', '), 'Install')) { return }

# Without the NuGet provider, Install-Module asks a question that nobody can answer.
if (-not (Get-PackageProvider -ListAvailable | Where-Object { $_.Name -eq 'NuGet' -and $_.Version -ge '2.8.5.201' })) {
    $null = Install-PackageProvider -Name NuGet -MinimumVersion 2.8.5.201 -Force
}
foreach ($module in $missing) {
    Install-Module -Name $module.name -RequiredVersion $module.version -Scope AllUsers -Force -AllowClobber -Confirm:$false
}
