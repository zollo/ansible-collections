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
        name = @{ type = 'str' }
        path = @{ type = 'str' }
        force = @{ type = 'bool'; default = $false }
        timeout = @{ type = 'int'; default = 600 }
        state = @{ type = 'str'; choices = 'absent', 'present', 'restored'; default = 'present' }
    }
    required_if = @(, @('state', 'present', @(, 'name')))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$database = $module.Params.database
$name = $module.Params.name
$force = $module.Params.force
$server = @{ Connection = Connect-Mssql -Module $module }

Function Stop-Session([String]$Target) {
    foreach ($session in Get-MssqlSession @server -Database $Target) {
        # A session that ends by itself in the meantime makes KILL fail.
        try { Invoke-MssqlQuery @server -Query "KILL $($session.session_id)" }
        catch { if ($_.Exception.GetBaseException().Number -ne 6106) { throw } }
    }
}

Function Remove-Snapshot([String]$Snapshot) {
    if ($force) { Stop-Session $Snapshot }
    Invoke-MssqlQuery @server -Query "DROP DATABASE $(ConvertTo-SqlName -Name $Snapshot)"
}

Function New-Snapshot {
    $query = 'SELECT name, physical_name FROM sys.master_files WHERE database_id = DB_ID(@database) AND type = 0'
    $files = Invoke-MssqlQuery @server -Query $query -Parameters @{ database = $database }
    $clauses = foreach ($file in $files) {
        $folder = if ($module.Params.path) { $module.Params.path } else { [IO.Path]::GetDirectoryName($file.physical_name) }
        # The names in SQL Server can have characters that a file name cannot.
        $target = [IO.Path]::Combine($folder, "snapshot_$([Guid]::NewGuid().ToString('N')).ss")
        '(NAME = {0}, FILENAME = {1})' -f (ConvertTo-SqlName -Name $file.name), (ConvertTo-SqlString -Value $target)
    }
    $names = (ConvertTo-SqlName -Name $name), (ConvertTo-SqlName -Name $database)
    $query = "CREATE DATABASE $($names[0]) ON $($clauses -join ', ') AS SNAPSHOT OF $($names[1])"
    Invoke-MssqlQuery @server -Query $query -Timeout $module.Params.timeout
}

try {
    $all = @(Get-MssqlSnapshot @server -Database $database)
    $module.Diff.before = @{ snapshots = [String[]]@($all | ForEach-Object { $_.name }) }
    $selected = @($all | Where-Object { -not $name -or $_.name -eq $name })
    $after = $all

    if ($module.Params.state -eq 'absent') {
        foreach ($snapshot in $selected) {
            $module.Result.changed = $true
            if (-not $module.CheckMode) { Remove-Snapshot $snapshot.name }
        }
        $after = @($all | Where-Object { $_.name -notin $selected.name })
    }
    elseif (-not (Test-MssqlDatabase @server -Database $database)) {
        $module.FailJson("There is no database $database")
    }
    elseif ($module.Params.state -eq 'present') {
        if (-not $selected) {
            if (Test-MssqlDatabase @server -Database $name) {
                $module.FailJson("$name exists already, but it is not a snapshot of $database")
            }
            $module.Result.changed = $true
            if ($module.CheckMode) {
                $after = $all + @{ name = $name; database = $database; created = $null }
            }
            else {
                New-Snapshot
                $after = @(Get-MssqlSnapshot @server -Database $database)
            }
        }
    }
    else {
        if (-not $selected) {
            $module.FailJson("There is no snapshot $name of the database $database".Replace('  ', ' '))
        }
        $source = $selected[-1]
        $others = @($all | Where-Object { $_.name -ne $source.name })
        if ($others -and -not $force) {
            $module.FailJson(
                "SQL Server only restores a database that has one snapshot. Set force to remove the others: " +
                ($others.name -join ', ')
            )
        }
        $module.Result.changed = $true
        if (-not $module.CheckMode) {
            foreach ($other in $others) { Remove-Snapshot $other.name }
            if ($force) {
                Stop-Session $source.name
                Stop-Session $database
            }
            $names = (ConvertTo-SqlName -Name $database), (ConvertTo-SqlString -Value $source.name)
            $query = "RESTORE DATABASE $($names[0]) FROM DATABASE_SNAPSHOT = $($names[1])"
            Invoke-MssqlQuery @server -Query $query -Timeout $module.Params.timeout
        }
        $module.Result.restored_from = $source.name
        $after = @($source)
    }
}
catch {
    $reason = Get-MssqlError -ErrorRecord $_
    $module.FailJson("Failed to manage the snapshots of ${database}: $reason", $_)
}
finally {
    $server.Connection.Close()
}

$module.Diff.after = @{ snapshots = [String[]]@($after | ForEach-Object { $_.name }) }
$module.Result.snapshots = @($after)
$module.ExitJson()
