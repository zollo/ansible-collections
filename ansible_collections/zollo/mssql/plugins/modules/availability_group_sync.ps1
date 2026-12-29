#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

# The names that dbatools uses for each choice.
$types = @{
    agent_alerts = 'AgentAlert'
    agent_categories = 'AgentCategory'
    agent_jobs = 'AgentJob'
    agent_operators = 'AgentOperator'
    agent_proxies = 'AgentProxy'
    agent_schedules = 'AgentSchedule'
    credentials = 'Credentials'
    custom_errors = 'CustomErrors'
    database_mail = 'DatabaseMail'
    database_owners = 'DatabaseOwner'
    linked_servers = 'LinkedServers'
    login_permissions = 'LoginPermissions'
    logins = 'Logins'
    sp_configure = 'SpConfigure'
    system_triggers = 'SystemTriggers'
}
$spec = @{
    options = @{
        name = @{ type = 'str'; required = $true }
        include = @{
            type = 'list'
            elements = 'str'
            choices = @($types.Keys | Sort-Object)
            default = 'logins', 'login_permissions'
        }
        login = @{ type = 'list'; elements = 'str' }
        exclude_login = @{ type = 'list'; elements = 'str' }
        job = @{ type = 'list'; elements = 'str' }
        exclude_job = @{ type = 'list'; elements = 'str' }
        disable_jobs = @{ type = 'bool'; default = $false }
        force = @{ type = 'bool'; default = $false }
        secondary_username = @{ type = 'str' }
        secondary_password = @{ type = 'str'; no_log = $true }
    }
    required_together = @(, @('secondary_username', 'secondary_password'))
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
Import-DbatoolsModule -Module $module

$credential = Get-MssqlCredential -Username $module.Params.sql_username -Password $module.Params.sql_password
$secondary = Get-MssqlCredential -Username $module.Params.secondary_username -Password $module.Params.secondary_password
if (-not $secondary) { $secondary = $credential }

try {
    $server = Connect-DbaInstance -SqlInstance $module.Params.sql_instance -SqlCredential $credential
    $group = Get-DbaAvailabilityGroup -SqlInstance $server -AvailabilityGroup $name -EnableException
}
catch {
    $module.FailJson("Failed to get the availability group ${name}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
if (-not $group) {
    $module.FailJson("There is no availability group $name")
}

$sync = @{
    AvailabilityGroup = $name
    Exclude = [String[]]($types.Keys | Where-Object { $_ -notin $module.Params.include } | ForEach-Object { $types[$_] })
    EnableException = $true
    Confirm = $false
    Force = $module.Params.force
    DisableJobOnDestination = $module.Params.disable_jobs
}
if ($credential) { $sync.PrimarySqlCredential = $credential }
if ($secondary) { $sync.SecondarySqlCredential = $secondary }
if ($module.Params.login) { $sync.Login = $module.Params.login }
if ($module.Params.exclude_login) { $sync.ExcludeLogin = $module.Params.exclude_login }
if ($module.Params.job) { $sync.Job = $module.Params.job }
if ($module.Params.exclude_job) { $sync.ExcludeJob = $module.Params.exclude_job }

# dbatools reports each login as copied when it synchronizes permissions, so look at the replicas for what changed.
$permissionQuery = @'
SELECT CONCAT(m.name, N' in ', r.name) COLLATE DATABASE_DEFAULT AS entry FROM sys.server_role_members AS s
JOIN sys.server_principals AS m ON m.principal_id = s.member_principal_id
JOIN sys.server_principals AS r ON r.principal_id = s.role_principal_id
UNION ALL
SELECT CONCAT(p.name, N' ', s.state, N' ', s.type, N' ', s.class, N' ', s.major_id) COLLATE DATABASE_DEFAULT
FROM sys.server_permissions AS s JOIN sys.server_principals AS p ON p.principal_id = s.grantee_principal_id
ORDER BY entry
'@

Function Get-Permission {
    $replicas = $group.AvailabilityReplicas.Name | Where-Object { $_ -ne $group.PrimaryReplica }
    $entries = foreach ($replica in $replicas) {
        $login = @{ SqlInstance = $replica }
        if ($secondary) { $login.SqlCredential = $secondary }
        $replica
        (Invoke-DbaQuery @login -Query $permissionQuery -EnableException).entry
    }
    $entries -join "`n"
}

try {
    $before = if ('login_permissions' -in $module.Params.include) { Get-Permission }
    # The host that the task connects to can be the listener or a secondary.
    $output = @(Sync-DbaAvailabilityGroup -Primary $group.PrimaryReplica @sync)
    $after = if ('login_permissions' -in $module.Params.include) { Get-Permission }
}
catch {
    $module.FailJson("Failed to synchronize the availability group ${name}: $(Get-MssqlError -ErrorRecord $_)", $_)
}

$module.Result.objects = @(
    foreach ($object in $output) {
        @{
            type = [String]$object.Type
            name = [String]$object.Name
            replica = [String]$object.DestinationServer
            status = ([String]$object.Status).ToLower()
            notes = [String]$object.Notes
        }
    }
)
$copied = $module.Result.objects | Where-Object { $_.type -ne 'Login Permissions' -and $_.status -eq 'successful' }
$module.Result.changed = [Boolean]$copied -or $before -cne $after
$failed = @($module.Result.objects | Where-Object { $_.status -like 'failed*' })
if ($failed) {
    $module.FailJson("Failed to copy: $(($failed | ForEach-Object { "$($_.name) ($($_.notes))" }) -join ', ')")
}
$module.ExitJson()
