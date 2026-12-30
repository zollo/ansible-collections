#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        target = @{ type = 'str'; required = $true }
        blocked = @{ type = 'bool'; required = $true }
        domain = @{ type = 'str' }
        domain_server = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$target = $module.Params.target
$blocked = $module.Params.blocked
$connection = @{}
if ($module.Params.domain) { $connection.Domain = $module.Params.domain }
if ($module.Params.domain_server) { $connection.Server = $module.Params.domain_server }

try {
    Import-Module -Name GroupPolicy
    $before = (Get-GPInheritance -Target $target @connection).GpoInheritanceBlocked
}
catch { $module.FailJson("Failed to read the Group Policy inheritance of ${target}: $_", $_) }

$module.Diff.before = @{ blocked = $before }
$module.Diff.after = @{ blocked = $blocked }
$module.Result.changed = $before -ne $blocked

if ($module.Result.changed -and -not $module.CheckMode) {
    $value = if ($blocked) { 'Yes' } else { 'No' }
    try { $null = Set-GPInheritance -Target $target -IsBlocked $value @connection }
    catch { $module.FailJson("Failed to change the Group Policy inheritance of ${target}: $_", $_) }
}

$module.ExitJson()
