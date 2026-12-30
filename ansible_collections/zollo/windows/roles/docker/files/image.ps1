# Downloads an image when the host does not have it.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Parameter(Mandatory)][String]$Docker,
    [Parameter(Mandatory)][String]$Image
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $true
if (Test-Path -LiteralPath $Docker) {
    # Docker writes to the error stream when it does not have the image, which would end the script.
    $ErrorActionPreference = 'Continue'
    $null = & $Docker image inspect $Image 2>&1
    $Ansible.Changed = $LASTEXITCODE -ne 0
}
if (-not $Ansible.Changed -or $Ansible.CheckMode) { return }

$output = & $Docker image pull --quiet $Image 2>&1
if ($LASTEXITCODE) { $Ansible.Failed = $true; "$output" }
