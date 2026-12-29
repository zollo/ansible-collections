# Turns the real-time protection of Microsoft Defender Antivirus on or off.
[CmdletBinding(SupportsShouldProcess)]
param ([Parameter(Mandatory)][Bool]$Enabled)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
if ((Get-MpComputerStatus).RealTimeProtectionEnabled -eq $Enabled) { return }

$Ansible.Changed = $true
if ($Ansible.CheckMode) { return }

Set-MpPreference -DisableRealtimeMonitoring (-not $Enabled)

# Defender needs a moment. Group Policy and tamper protection make it ignore the change without an error.
foreach ($attempt in 1..15) {
    if ((Get-MpComputerStatus).RealTimeProtectionEnabled -eq $Enabled) { return }
    Start-Sleep -Seconds 1
}
throw 'Microsoft Defender Antivirus ignored the change. Group Policy or tamper protection may control the setting'
