# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

Function Get-MssqlSnapshot {
    <#
    .SYNOPSIS
    Returns the database snapshots of an instance, the oldest first.
    #>
    Param (
        [Parameter(Mandatory)]$Connection,
        [String]$Database,
        [String]$Name
    )

    $query = @'
SELECT snapshot.name, source.name AS [database], snapshot.create_date AS created
FROM sys.databases AS snapshot
JOIN sys.databases AS source ON source.database_id = snapshot.source_database_id
WHERE (@database = N'' OR source.name = @database) AND (@name = N'' OR snapshot.name = @name)
ORDER BY snapshot.create_date, snapshot.database_id
'@
    Invoke-MssqlQuery -Connection $Connection -Query $query -Parameters @{ database = $Database; name = $Name }
}

Function Get-MssqlSession {
    <#
    .SYNOPSIS
    Returns the user sessions in a database, except the one that asks.
    #>
    Param (
        [Parameter(Mandatory)]$Connection,
        [Parameter(Mandatory)][String]$Database
    )

    $query = @'
SELECT s.session_id, s.login_name, s.host_name, s.program_name, s.status, s.login_time, b.event_info AS last_statement
FROM sys.dm_exec_sessions AS s
OUTER APPLY sys.dm_exec_input_buffer(s.session_id, NULL) AS b
WHERE s.database_id = DB_ID(@database) AND s.is_user_process = 1 AND s.session_id <> @@SPID
ORDER BY s.session_id
'@
    Invoke-MssqlQuery -Connection $Connection -Query $query -Parameters @{ database = $Database }
}

Function Test-MssqlDatabase {
    <#
    .SYNOPSIS
    Returns whether a database exists.
    #>
    Param (
        [Parameter(Mandatory)]$Connection,
        [Parameter(Mandatory)][String]$Database
    )

    $query = 'SELECT CAST(COUNT(*) AS bit) AS found FROM sys.databases WHERE name = @database'
    (Invoke-MssqlQuery -Connection $Connection -Query $query -Parameters @{ database = $Database }).found
}

Function Get-MssqlAgentJob {
    <#
    .SYNOPSIS
    Returns the jobs of SQL Server Agent, sorted by name.
    #>
    Param ([Parameter(Mandatory)]$Connection)

    $query = @'
DECLARE @running TABLE (job_id uniqueidentifier, started datetime);
INSERT INTO @running
SELECT job_id, start_execution_date FROM msdb.dbo.sysjobactivity
WHERE session_id = (SELECT MAX(session_id) FROM msdb.dbo.syssessions)
    AND start_execution_date IS NOT NULL AND stop_execution_date IS NULL;

SELECT CAST(j.job_id AS nvarchar(36)) AS id, j.name, j.description, CAST(j.enabled AS bit) AS enabled,
    SUSER_SNAME(j.owner_sid) AS owner, c.name AS category, j.date_created AS created, j.date_modified AS modified,
    CAST(CASE WHEN r.job_id IS NULL THEN 0 ELSE 1 END AS bit) AS running,
    CASE h.run_status WHEN 0 THEN 'failed' WHEN 1 THEN 'succeeded' WHEN 2 THEN 'retried' WHEN 3 THEN 'canceled' END
        AS last_outcome,
    CASE WHEN h.run_date > 0 THEN msdb.dbo.agent_datetime(h.run_date, h.run_time) END AS last_run,
    ISNULL(h.instance_id, 0) AS last_history_id
FROM msdb.dbo.sysjobs AS j
LEFT JOIN msdb.dbo.syscategories AS c ON c.category_id = j.category_id
LEFT JOIN @running AS r ON r.job_id = j.job_id
OUTER APPLY (
    SELECT TOP (1) instance_id, run_status, run_date, run_time FROM msdb.dbo.sysjobhistory
    WHERE job_id = j.job_id AND step_id = 0 ORDER BY instance_id DESC
) AS h
ORDER BY j.name;
'@
    $jobs = @(Invoke-MssqlQuery -Connection $Connection -Query $query)

    $query = @'
SELECT DISTINCT CAST(job_id AS nvarchar(36)) AS id, database_name FROM msdb.dbo.sysjobsteps
WHERE subsystem = N'TSQL' AND database_name IS NOT NULL ORDER BY database_name
'@
    $databases = @(Invoke-MssqlQuery -Connection $Connection -Query $query)
    foreach ($job in $jobs) {
        $job.databases = [String[]]@($databases | Where-Object { $_.id -eq $job.id } | ForEach-Object { $_.database_name })
        $job
    }
}

$exports = @(
    'Get-MssqlAgentJob', 'Get-MssqlSession', 'Get-MssqlSnapshot', 'Test-MssqlDatabase'
)
Export-ModuleMember -Function $exports
