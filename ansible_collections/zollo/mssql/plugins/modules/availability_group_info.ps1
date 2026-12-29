#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

$spec = @{
    options = @{
        name = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$groupQuery = @'
SELECT CAST(g.group_id AS nvarchar(36)) AS id, g.name, LOWER(g.cluster_type_desc) AS cluster_type,
    s.primary_replica, LOWER(s.synchronization_health_desc) AS health,
    (SELECT TOP (1) dns_name FROM sys.availability_group_listeners AS l WHERE l.group_id = g.group_id) AS listener
FROM sys.availability_groups AS g
LEFT JOIN sys.dm_hadr_availability_group_states AS s ON s.group_id = g.group_id
WHERE @name = N'' OR g.name = @name
ORDER BY g.name
'@
$replicaQuery = @'
SELECT CAST(r.group_id AS nvarchar(36)) AS group_id, r.replica_server_name AS name, LOWER(s.role_desc) AS role,
    LOWER(r.availability_mode_desc) AS availability_mode, LOWER(r.failover_mode_desc) AS failover_mode,
    LOWER(s.connected_state_desc) AS connection, LOWER(s.synchronization_health_desc) AS health, r.endpoint_url
FROM sys.availability_replicas AS r
LEFT JOIN sys.dm_hadr_availability_replica_states AS s ON s.replica_id = r.replica_id
ORDER BY r.replica_server_name
'@
$databaseQuery = @'
SELECT CAST(group_id AS nvarchar(36)) AS group_id, database_name AS name
FROM sys.availability_databases_cluster ORDER BY database_name
'@

$connection = Connect-Mssql -Module $module
try {
    $groups = @(Invoke-MssqlQuery -Connection $connection -Query $groupQuery -Parameters @{ name = [String]$module.Params.name })
    $replicas = @(Invoke-MssqlQuery -Connection $connection -Query $replicaQuery)
    $databases = @(Invoke-MssqlQuery -Connection $connection -Query $databaseQuery)
}
catch {
    $module.FailJson("Failed to get the availability groups: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$module.Result.availability_groups = @(
    foreach ($group in $groups) {
        $group.replicas = @(
            foreach ($replica in $replicas | Where-Object { $_.group_id -eq $group.id }) {
                $null = $replica.Remove('group_id')
                $replica
            }
        )
        $group.databases = [String[]]@($databases | Where-Object { $_.group_id -eq $group.id } | ForEach-Object { $_.name })
        $group
    }
)
$module.ExitJson()
