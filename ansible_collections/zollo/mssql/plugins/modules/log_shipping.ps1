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
        secondary_instance = @{ type = 'str'; required = $true }
        secondary_username = @{ type = 'str' }
        secondary_password = @{ type = 'str'; no_log = $true }
        secondary_database_suffix = @{ type = 'str'; default = '' }
        shared_path = @{ type = 'str' }
        local_path = @{ type = 'str' }
        copy_path = @{ type = 'str' }
        backup_interval = @{ type = 'int'; default = 15 }
        copy_interval = @{ type = 'int'; default = 15 }
        restore_interval = @{ type = 'int'; default = 15 }
        compress = @{ type = 'bool'; default = $true }
        initialize = @{ type = 'bool'; default = $true }
        remove_secondary_database = @{ type = 'bool'; default = $false }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
    }
    required_if = @(, @('state', 'present', @('shared_path', 'copy_path')))
    required_together = @(, @('secondary_username', 'secondary_password'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$database = $module.Params.database
$secondaryDatabase = $database + $module.Params.secondary_database_suffix
foreach ($option in 'backup_interval', 'copy_interval', 'restore_interval') {
    if ($module.Params.$option -lt 1 -or $module.Params.$option -gt 1439) {
        $module.FailJson("$option must be between 1 and 1439 minutes")
    }
}

$query = @'
SELECT p.primary_database, s.secondary_server, s.secondary_database
FROM msdb.dbo.log_shipping_primary_databases AS p
LEFT JOIN msdb.dbo.log_shipping_primary_secondaries AS s ON s.primary_id = p.primary_id
WHERE p.primary_database = @database
'@
$connection = Connect-Mssql -Module $module
try {
    $exists = Test-MssqlDatabase -Connection $connection -Database $database
    $current = @(Invoke-MssqlQuery -Connection $connection -Query $query -Parameters @{ database = $database })
}
catch {
    $module.FailJson("Failed to read the log shipping of ${database}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$present = $module.Params.state -eq 'present'
if ($present -and -not $exists) {
    $module.FailJson("There is no database $database")
}
if ($present -and $current -and $current[0].secondary_database -ne $secondaryDatabase) {
    $module.FailJson(
        "The database $database already ships its log to '$($current[0].secondary_server)', " +
        "database '$($current[0].secondary_database)'. Remove that first"
    )
}

$module.Result.changed = $present -ne ($current.Count -gt 0)
$module.Diff.before = @{ log_shipping = $current.Count -gt 0 }
$module.Diff.after = @{ log_shipping = $present }
if (-not $module.Result.changed -or $module.CheckMode) {
    $module.ExitJson()
}

Import-DbatoolsModule -Module $module
$credential = Get-MssqlCredential -Username $module.Params.sql_username -Password $module.Params.sql_password
$secondary = Get-MssqlCredential -Username $module.Params.secondary_username -Password $module.Params.secondary_password

try {
    if ($present) {
        $arguments = @{
            SourceSqlInstance = $module.Params.sql_instance
            DestinationSqlInstance = $module.Params.secondary_instance
            Database = $database
            SharedPath = $module.Params.shared_path
            CopyDestinationFolder = $module.Params.copy_path
            SecondaryDatabaseSuffix = $module.Params.secondary_database_suffix
            CompressBackup = $module.Params.compress
            NoRecovery = $true
            EnableException = $true
            Confirm = $false
        }
        foreach ($job in 'Backup', 'Copy', 'Restore') {
            $arguments["${job}ScheduleFrequencyType"] = 'Daily'
            $arguments["${job}ScheduleFrequencyInterval"] = 1
            $arguments["${job}ScheduleFrequencySubdayType"] = 'Minutes'
            $arguments["${job}ScheduleFrequencySubdayInterval"] = $module.Params."$($job.ToLower())_interval"
        }
        if ($module.Params.local_path) { $arguments.LocalPath = $module.Params.local_path }
        if ($module.Params.initialize) { $arguments.GenerateFullBackup = $true }
        else { $arguments.NoInitialization = $true }
        if ($credential) { $arguments.SourceSqlCredential = $credential }
        if ($secondary) { $arguments.DestinationSqlCredential = $secondary }

        $result = Invoke-DbaDbLogShipping @arguments
        if ($result.Result -ne 'Success') {
            $module.FailJson("Failed to set up log shipping for ${database}: $($result.Comment)")
        }
    }
    else {
        $arguments = @{
            PrimarySqlInstance = $module.Params.sql_instance
            SecondarySqlInstance = $module.Params.secondary_instance
            Database = $database
            RemoveSecondaryDatabase = $module.Params.remove_secondary_database
            EnableException = $true
            Confirm = $false
        }
        if ($credential) { $arguments.PrimarySqlCredential = $credential }
        if ($secondary) { $arguments.SecondarySqlCredential = $secondary }
        $null = Remove-DbaDbLogShipping @arguments
    }
}
catch {
    $action = if ($present) { 'set up' } else { 'remove' }
    $module.FailJson("Failed to $action log shipping for ${database}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
$module.ExitJson()
