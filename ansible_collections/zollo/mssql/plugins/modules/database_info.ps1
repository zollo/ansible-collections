#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

$spec = @{
    options = @{
        name = @{ type = 'list'; elements = 'str' }
        include_system = @{ type = 'bool'; default = $false }
        recovery_model = @{ type = 'str'; choices = 'bulk_logged', 'full', 'simple' }
        status = @{
            type = 'list'
            elements = 'str'
            choices = 'emergency', 'offline', 'online', 'recovering', 'recovery_pending', 'restoring', 'suspect'
        }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

# The history can have backups of an earlier database with the same name, from before this one was created.
$query = @'
SELECT d.name, LOWER(d.state_desc) AS status, LOWER(d.recovery_model_desc) AS recovery_model,
    d.compatibility_level, d.collation_name AS collation, SUSER_SNAME(d.owner_sid) AS owner, d.create_date AS created,
    d.is_read_only AS read_only, d.is_cdc_enabled AS cdc_enabled, d.is_query_store_on AS query_store_enabled,
    CAST(CASE WHEN d.database_id <= 4 OR d.is_distributor = 1 THEN 1 ELSE 0 END AS bit) AS [system],
    (SELECT CAST(SUM(CAST(size AS bigint)) * 8 / 1024.0 AS float) FROM sys.master_files AS f
        WHERE f.database_id = d.database_id) AS size_mb,
    (SELECT COUNT(*) FROM sys.dm_exec_sessions AS s
        WHERE s.database_id = d.database_id AND s.is_user_process = 1 AND s.session_id <> @@SPID) AS sessions,
    (SELECT MAX(backup_finish_date) FROM msdb.dbo.backupset AS b
        WHERE b.database_name = d.name AND b.type = 'D' AND b.backup_finish_date >= d.create_date) AS last_full_backup,
    (SELECT MAX(backup_finish_date) FROM msdb.dbo.backupset AS b
        WHERE b.database_name = d.name AND b.type = 'I' AND b.backup_finish_date >= d.create_date) AS last_differential_backup,
    (SELECT MAX(backup_finish_date) FROM msdb.dbo.backupset AS b
        WHERE b.database_name = d.name AND b.type = 'L' AND b.backup_finish_date >= d.create_date) AS last_log_backup,
    CASE WHEN EXISTS (SELECT * FROM msdb.dbo.log_shipping_primary_databases AS p WHERE p.primary_database = d.name)
            THEN 'primary'
        WHEN EXISTS (SELECT * FROM msdb.dbo.log_shipping_secondary_databases AS s WHERE s.secondary_database = d.name)
            THEN 'secondary' END AS log_shipping_role,
    CAST(CASE WHEN d.state = 0 AND HAS_DBACCESS(d.name) = 1 THEN 1 ELSE 0 END AS bit) AS accessible
FROM sys.databases AS d
WHERE d.source_database_id IS NULL
ORDER BY d.name
'@

# The built-in users, such as dbo and guest, have the first four IDs.
$userQuery = @'
SELECT p.name, SUSER_SNAME(p.sid) AS login FROM {0}.sys.database_principals AS p
WHERE p.type IN ('E', 'G', 'S', 'U', 'X') AND p.principal_id > 4 ORDER BY p.name
'@

$connection = Connect-Mssql -Module $module
try {
    $databases = @(Invoke-MssqlQuery -Connection $connection -Query $query)
    if ($module.Params.name) { $databases = @($databases | Where-Object { $_.name -in $module.Params.name }) }
    elseif (-not $module.Params.include_system) { $databases = @($databases | Where-Object { -not $_.system }) }
    if ($module.Params.recovery_model) {
        $databases = @($databases | Where-Object { $_.recovery_model -eq $module.Params.recovery_model })
    }
    if ($module.Params.status) { $databases = @($databases | Where-Object { $_.status -in $module.Params.status }) }

    foreach ($database in $databases) {
        $database.users = @()
        if (-not $database.accessible) { continue }
        $query = $userQuery -f (ConvertTo-SqlName -Name $database.name)
        $database.users = @(Invoke-MssqlQuery -Connection $connection -Query $query)
    }
}
catch {
    $module.FailJson("Failed to get the databases: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$module.Result.databases = $databases
$module.ExitJson()
