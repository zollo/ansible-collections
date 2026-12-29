#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

$module = [Ansible.Basic.AnsibleModule]::Create($args, @{ supports_check_mode = $true }, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$query = @'
SELECT CAST(SERVERPROPERTY('ServerName') AS nvarchar(256)) AS name,
    CAST(SERVERPROPERTY('MachineName') AS nvarchar(256)) AS computer_name,
    ISNULL(CAST(SERVERPROPERTY('InstanceName') AS nvarchar(256)), N'MSSQLSERVER') AS instance_name,
    CAST(SERVERPROPERTY('Edition') AS nvarchar(256)) AS edition,
    CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(256)) AS version,
    CAST(SERVERPROPERTY('ProductLevel') AS nvarchar(256)) AS product_level,
    CAST(SERVERPROPERTY('ProductUpdateLevel') AS nvarchar(256)) AS update_level,
    CAST(SERVERPROPERTY('ProductUpdateReference') AS nvarchar(256)) AS update_reference,
    CAST(SERVERPROPERTY('Collation') AS nvarchar(256)) AS collation,
    CAST(SERVERPROPERTY('IsClustered') AS bit) AS [clustered],
    CAST(SERVERPROPERTY('IsHadrEnabled') AS bit) AS availability_groups_enabled,
    CAST(SERVERPROPERTY('IsIntegratedSecurityOnly') AS bit) AS windows_authentication_only,
    CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(512)) AS data_path,
    CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(512)) AS log_path,
    CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(512)) AS backup_path,
    CAST(SERVERPROPERTY('ErrorLogFileName') AS nvarchar(512)) AS error_log,
    sqlserver_start_time AS started, cpu_count, physical_memory_kb / 1024 AS memory_mb
FROM sys.dm_os_sys_info
'@

$connection = Connect-Mssql -Module $module
try {
    $module.Result.instance = Invoke-MssqlQuery -Connection $connection -Query $query
}
catch {
    $module.FailJson("Failed to get the instance: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}
$module.ExitJson()
