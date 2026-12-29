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
        database = @{ type = 'str' }
        name = @{ type = 'str' }
        max_age = @{ type = 'int' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$connection = Connect-Mssql -Module $module
try {
    $filter = @{ Database = $module.Params.database; Name = $module.Params.name }
    $snapshots = @(Get-MssqlSnapshot -Connection $connection @filter)
    if ($null -ne $module.Params.max_age) {
        # The time of the server, because its clock wrote the dates.
        $query = 'SELECT DATEADD(hour, -@age, GETDATE()) AS oldest'
        $age = @{ age = $module.Params.max_age }
        $oldest = [DateTime](Invoke-MssqlQuery -Connection $connection -Query $query -Parameters $age).oldest
        $snapshots = @($snapshots | Where-Object { [DateTime]$_.created -ge $oldest })
    }
}
catch {
    $module.FailJson("Failed to get the snapshots: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$module.Result.snapshots = $snapshots
$module.ExitJson()
