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
        name = @{ type = 'list'; elements = 'str' }
        database = @{ type = 'str' }
        category = @{ type = 'list'; elements = 'str' }
        exclude_category = @{ type = 'list'; elements = 'str' }
        enabled = @{ type = 'bool' }
        script = @{ type = 'bool'; default = $false }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$connection = Connect-Mssql -Module $module
try {
    $jobs = @(
        Get-MssqlAgentJob -Connection $connection | Where-Object {
            $job = $_
            (-not $module.Params.name -or ($module.Params.name | Where-Object { $job.name -like $_ })) -and
            (-not $module.Params.database -or $module.Params.database -in $job.databases) -and
            (-not $module.Params.category -or $job.category -in $module.Params.category) -and
            $job.category -notin $module.Params.exclude_category -and
            ($null -eq $module.Params.enabled -or $job.enabled -eq $module.Params.enabled)
        }
    )
}
catch {
    $module.FailJson("Failed to get the jobs: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

if ($module.Params.script -and $jobs) {
    Import-DbatoolsModule -Module $module
    try {
        $credential = Get-MssqlCredential -Username $module.Params.sql_username -Password $module.Params.sql_password
        $server = Connect-DbaInstance -SqlInstance $module.Params.sql_instance -SqlCredential $credential
        foreach ($job in $jobs) {
            $object = $server.JobServer.Jobs | Where-Object { $_.JobID -eq $job.id }
            $job.script = @($object.Script()) -join "`r`nGO`r`n"
        }
    }
    catch {
        $module.FailJson("Failed to script the jobs: $(Get-MssqlError -ErrorRecord $_)", $_)
    }
}

foreach ($job in $jobs) { $null = $job.Remove('last_history_id') }
$module.Result.jobs = $jobs
$module.ExitJson()
