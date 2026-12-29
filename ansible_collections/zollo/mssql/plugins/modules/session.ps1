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
        login = @{ type = 'list'; elements = 'str' }
        exclude_login = @{ type = 'list'; elements = 'str' }
        timeout = @{ type = 'int'; default = 60 }
        state = @{ type = 'str'; choices = , 'absent'; default = 'absent' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$database = $module.Params.database
$connection = Connect-Mssql -Module $module

Function Get-Session {
    Get-MssqlSession -Connection $connection -Database $database | Where-Object {
        (-not $module.Params.login -or $_.login_name -in $module.Params.login) -and
        $_.login_name -notin $module.Params.exclude_login
    }
}

try {
    if (-not (Test-MssqlDatabase -Connection $connection -Database $database)) {
        $module.FailJson("There is no database $database")
    }
    $sessions = @(Get-Session)
    $module.Result.sessions = $sessions
    $module.Result.changed = $sessions.Count -gt 0

    if (-not $module.CheckMode) {
        foreach ($session in $sessions) {
            # A session that ends by itself in the meantime makes KILL fail.
            try { Invoke-MssqlQuery -Connection $connection -Query "KILL $($session.session_id)" }
            catch { if ($_.Exception.GetBaseException().Number -ne 6106) { throw } }
        }

        # KILL returns at once, but the session stays until its transaction is rolled back. The session ID alone
        # is not enough, because SQL Server gives it to the next client.
        $killed = @($sessions | ForEach-Object { "$($_.session_id) $($_.login_time)" })
        $deadline = (Get-Date).AddSeconds($module.Params.timeout)
        while ($killed) {
            $left = @(Get-Session | Where-Object { "$($_.session_id) $($_.login_time)" -in $killed })
            if (-not $left) { break }
            if ((Get-Date) -gt $deadline) {
                $module.FailJson("Sessions still in ${database}: $($left.session_id -join ', ')")
            }
            Start-Sleep -Milliseconds 500
        }
    }
}
catch {
    $module.FailJson("Failed to end the sessions in ${database}: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}
$module.ExitJson()
