#!powershell

# Copyright: (c) 2017, David Baumann (@daBONDi), for win_defender_exclusion, which this module is based on
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        type = @{ type = 'str'; choices = 'extension', 'ip_address', 'path', 'process'; default = 'path' }
        values = @{ type = 'list'; elements = 'str'; required = $true }
        state = @{ type = 'str'; choices = 'absent', 'present', 'pure'; default = 'present' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$state = $module.Params.state
$property = @{
    extension = 'ExclusionExtension'
    ip_address = 'ExclusionIpAddress'
    path = 'ExclusionPath'
    process = 'ExclusionProcess'
}[$module.Params.type]

Function Get-Exclusion {
    , [String[]]@((Get-MpPreference).$property | Where-Object { $_ } | Sort-Object)
}

$values = @($module.Params.values | ForEach-Object { $_.Trim() } | Where-Object { $_ } | Sort-Object -Unique)

try { $before = Get-Exclusion }
catch { $module.FailJson("Failed to read the settings of Microsoft Defender Antivirus: $_", $_) }

# Windows ignores case in all of these.
$add = @(if ($state -ne 'absent') { $values | Where-Object { $_ -notin $before } })
$remove = @(
    switch ($state) {
        absent { $before | Where-Object { $_ -in $values } }
        pure { $before | Where-Object { $_ -notin $values } }
    }
)

$module.Result.changed = $add.Count -gt 0 -or $remove.Count -gt 0
$after = [String[]]@(@($before | Where-Object { $_ -notin $remove }) + $add | Sort-Object)

if ($module.Result.changed -and -not $module.CheckMode) {
    try {
        if ($add) {
            $new = @{ $property = $add }
            Add-MpPreference @new
        }
        if ($remove) {
            $old = @{ $property = $remove }
            Remove-MpPreference @old
        }
        $after = Get-Exclusion
    }
    catch { $module.FailJson("Failed to change the exclusions: $_", $_) }

    # Group Policy and tamper protection make Defender ignore the change without an error.
    $missing = @($add | Where-Object { $_ -notin $after }) + @($remove | Where-Object { $_ -in $after })
    if ($missing) {
        $module.FailJson(
            "Microsoft Defender Antivirus ignored the change of: $($missing -join ', '). " +
            "Group Policy or tamper protection may control the exclusions"
        )
    }
}

$module.Diff.before = @{ $module.Params.type = $before }
$module.Diff.after = @{ $module.Params.type = $after }
$module.Result.exclusions = $after
$module.ExitJson()
