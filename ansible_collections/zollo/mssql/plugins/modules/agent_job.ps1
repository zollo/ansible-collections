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
        name = @{ type = 'str'; required = $true }
        enabled = @{ type = 'bool' }
        owner = @{ type = 'str' }
        wait = @{ type = 'bool'; default = $false }
        timeout = @{ type = 'int'; default = 3600 }
        state = @{ type = 'str'; choices = 'absent', 'present', 'started', 'stopped'; default = 'present' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
$state = $module.Params.state
$connection = Connect-Mssql -Module $module

Function Get-AgentJob {
    Get-MssqlAgentJob -Connection $connection | Where-Object { $_.name -eq $name }
}

Function Wait-AgentJob([ScriptBlock]$Until) {
    $deadline = (Get-Date).AddSeconds($module.Params.timeout)
    while ($true) {
        $job = Get-AgentJob
        if (& $Until $job) { return $job }
        if ((Get-Date) -gt $deadline) {
            $module.FailJson("The job $name did not finish within $($module.Params.timeout) seconds")
        }
        Start-Sleep -Seconds 1
    }
}

Function Invoke-Procedure([String]$Procedure, [String]$Set = '', [Hashtable]$Parameters = @{}) {
    $Parameters.name = $name
    $query = "EXEC msdb.dbo.$Procedure @job_name = @name$Set"
    $null = Invoke-MssqlQuery -Connection $connection -Query $query -Parameters $Parameters
}

Function ConvertTo-Diff($Job) {
    if (-not $Job) { return @{} }
    @{ enabled = $Job.enabled; owner = $Job.owner; running = $Job.running }
}

try {
    $before = Get-AgentJob
    $module.Diff.before = ConvertTo-Diff $before
    $after = $before

    if ($state -eq 'absent') {
        if ($before) {
            $module.Result.changed = $true
            if (-not $module.CheckMode) { Invoke-Procedure 'sp_delete_job' }
        }
        $after = $null
    }
    elseif (-not $before) {
        $module.FailJson("There is no job $name")
    }
    else {
        $set = ''
        $parameters = @{}
        if ($null -ne $module.Params.enabled -and $module.Params.enabled -ne $before.enabled) {
            $set += ', @enabled = @enabled'
            $parameters.enabled = [Int]$module.Params.enabled
        }
        if ($module.Params.owner -and $module.Params.owner -ne $before.owner) {
            $set += ', @owner_login_name = @owner'
            $parameters.owner = $module.Params.owner
        }
        $start = $state -eq 'started' -and -not $before.running
        $stop = $state -eq 'stopped' -and $before.running
        $module.Result.changed = [Boolean]($set -or $start -or $stop)

        if ($module.CheckMode) {
            if ($parameters.ContainsKey('enabled')) { $after.enabled = $module.Params.enabled }
            if ($parameters.ContainsKey('owner')) { $after.owner = $module.Params.owner }
            if ($start -or $stop) { $after.running = $start }
        }
        else {
            if ($set) { Invoke-Procedure -Procedure 'sp_update_job' -Set $set -Parameters $parameters }
            if ($start) { Invoke-Procedure 'sp_start_job' }
            if ($stop) {
                Invoke-Procedure 'sp_stop_job'
                $null = Wait-AgentJob { Param ($job) -not $job.running }
            }
            if ($state -eq 'started' -and $module.Params.wait) {
                # Right after the start, the job neither runs nor has a new entry in its history.
                $after = Wait-AgentJob { Param ($job) -not $job.running -and $job.last_history_id -gt $before.last_history_id }
                if ($after.last_outcome -ne 'succeeded') {
                    $module.FailJson("The job $name ended with the outcome $($after.last_outcome)")
                }
            }
            $after = Get-AgentJob
        }
    }
}
catch {
    $module.FailJson("Failed to manage the job ${name}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$module.Diff.after = ConvertTo-Diff $after
if ($after) {
    $null = $after.Remove('last_history_id')
    $module.Result.job = $after
}
$module.ExitJson()
