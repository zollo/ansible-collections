#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._MssqlObjects

$spec = @{
    options = @{
        database = @{ type = 'str'; required = $true }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$connection = Connect-Mssql -Module $module
try {
    if (-not (Test-MssqlDatabase -Connection $connection -Database $module.Params.database)) {
        $module.FailJson("There is no database $($module.Params.database)")
    }
    $module.Result.sessions = @(Get-MssqlSession -Connection $connection -Database $module.Params.database)
}
catch {
    $module.FailJson("Failed to get the sessions: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}
$module.ExitJson()
