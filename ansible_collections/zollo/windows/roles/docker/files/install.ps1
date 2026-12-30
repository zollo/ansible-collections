# Installs Docker Engine from its zip file when the installed version differs, and makes sure that it runs.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Parameter(Mandatory)][String]$Version,
    [Parameter(Mandatory)][String]$Url,
    [Parameter(Mandatory)][String]$Path,
    # Docker has to read its configuration again.
    [Bool]$Reload
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$daemon = "$Path\dockerd.exe"
$service = Get-Service -Name docker -ErrorAction SilentlyContinue
$installed = if (Test-Path -LiteralPath $daemon) { ((& $daemon --version) -join ' ') -replace '^.*version ([^,\s]+).*$', '$1' }
$running = $service -and $service.Status -eq 'Running' -and $service.StartType -eq 'Automatic'
$Ansible.Changed = $installed -ne $Version -or -not $running -or $Reload
if (-not $Ansible.Changed -or $Ansible.CheckMode) { return }

if ($installed -ne $Version) {
    $folder = Join-Path -Path $Ansible.Tmpdir -ChildPath docker
    $archive = "$folder.zip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 'Tls12'
    [Net.WebClient]::new().DownloadFile($Url, $archive)
    Expand-Archive -LiteralPath $archive -DestinationPath $folder

    # Stop it only now, so that a failed download leaves it running.
    if ($service) { Stop-Service -Name docker -Force }
    $null = New-Item -Path $Path -ItemType Directory -Force
    Get-ChildItem -LiteralPath "$folder\docker" | Copy-Item -Destination $Path -Recurse -Force
}
if (-not $service) {
    & $daemon --register-service
    if ($LASTEXITCODE) { throw "dockerd could not register its service, exit code $LASTEXITCODE" }
}
elseif ($Reload) {
    Stop-Service -Name docker -Force
}
Set-Service -Name docker -StartupType Automatic
Start-Service -Name docker
