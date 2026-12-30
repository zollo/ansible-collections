#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        source = @{
            type = 'str'
            choices = 'FileShares', 'InternalDefinitionUpdateServer', 'MicrosoftUpdateServer', 'MMPC'
        }
        retries = @{ type = 'int'; default = 3 }
        delay = @{ type = 'int'; default = 10 }
    }
    supports_check_mode = $false
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

Function Get-DefenderVersion {
    $status = Get-MpComputerStatus
    @{
        antispyware_signature = [String]$status.AntispywareSignatureVersion
        antivirus_signature = [String]$status.AntivirusSignatureVersion
        engine = [String]$status.AMEngineVersion
        network_inspection_engine = [String]$status.NISEngineVersion
        network_inspection_signature = [String]$status.NISSignatureVersion
        platform = [String]$status.AMProductVersion
    }
}

$update = @{}
if ($module.Params.source) { $update.UpdateSource = $module.Params.source }

try { $before = Get-DefenderVersion }
catch { $module.FailJson("Failed to read the status of Microsoft Defender Antivirus: $_", $_) }

# Right after an installation, Defender refuses the command until its own first update is done.
for ($attempt = 0; ; $attempt++) {
    try {
        Update-MpSignature @update
        break
    }
    catch {
        if ($attempt -ge $module.Params.retries) {
            $module.FailJson("Failed to update Microsoft Defender Antivirus after $($attempt + 1) attempts: $_", $_)
        }
        Start-Sleep -Seconds $module.Params.delay
    }
}

try { $after = Get-DefenderVersion }
catch { $module.FailJson("Failed to read the status after the update: $_", $_) }

$module.Result.changed = @($after.Keys | Where-Object { $after.$_ -ne $before.$_ }).Count -gt 0
$module.Result.versions = $after
$module.Diff.before = $before
$module.Diff.after = $after
$module.ExitJson()
