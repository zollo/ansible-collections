#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

$spec = @{
    options = @{
        path = @{ type = 'str'; required = $true }
        timeout = @{ type = 'int'; default = 600 }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$types = @{
    1 = 'full'; 2 = 'log'; 4 = 'file'; 5 = 'differential'; 6 = 'file_differential'; 7 = 'partial'
    8 = 'partial_differential'
}
$connection = Connect-Mssql -Module $module
$arguments = @{ Connection = $connection; Timeout = $module.Params.timeout }

try {
    $path = $module.Params.path
    if (-not [IO.Path]::IsPathRooted($path)) {
        $query = "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(512)) AS path"
        $path = [IO.Path]::Combine((Invoke-MssqlQuery @arguments -Query $query).path, $path)
    }

    $query = 'SELECT GETDATE() AS now'
    $now = [DateTime](Invoke-MssqlQuery @arguments -Query $query).now
    $headers = Invoke-MssqlQuery @arguments -Query 'RESTORE HEADERONLY FROM DISK = @path' -Parameters @{ path = $path }
    $module.Result.path = $path
    $module.Result.backups = @(
        foreach ($header in $headers) {
            $query = 'RESTORE FILELISTONLY FROM DISK = @path WITH FILE = @position'
            $files = Invoke-MssqlQuery @arguments -Query $query -Parameters @{ path = $path; position = $header.Position }
            @{
                position = $header.Position
                name = $header.BackupName
                type = $types[[Int]$header.BackupType]
                database = $header.DatabaseName
                server = $header.ServerName
                version = "$($header.SoftwareVersionMajor).$($header.SoftwareVersionMinor).$($header.SoftwareVersionBuild)"
                recovery_model = ([String]$header.RecoveryModel).ToLower().Replace('-', '_')
                started = $header.BackupStartDate
                finished = $header.BackupFinishDate
                age_hours = [Math]::Round(($now - [DateTime]$header.BackupFinishDate).TotalHours, 2)
                size_mb = [Math]::Round($header.BackupSize / 1MB, 2)
                compressed_size_mb = [Math]::Round($header.CompressedBackupSize / 1MB, 2)
                copy_only = $header.IsCopyOnly
                damaged = $header.IsDamaged
                checksums = $header.HasBackupChecksums
                encrypted = [Boolean]$header.EncryptorType
                # Strings, because JSON readers round numbers with this many digits.
                first_lsn = [String]$header.FirstLSN
                last_lsn = [String]$header.LastLSN
                files = @(
                    foreach ($file in $files) {
                        @{
                            name = $file.LogicalName
                            path = $file.PhysicalName
                            type = switch ($file.Type) { 'D' { 'data' } 'L' { 'log' } 'S' { 'filestream' } default { 'full_text' } }
                            size_mb = [Math]::Round($file.Size / 1MB, 2)
                        }
                    }
                )
            }
        }
    )
}
catch {
    $module.FailJson("Failed to read the backup ${path}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}
$module.ExitJson()
