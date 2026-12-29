#!powershell

# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.mssql.plugins.module_utils._Mssql

$spec = @{
    options = @{
        database = @{ type = 'str'; default = 'master' }
        query = @{ type = 'str' }
        path = @{ type = 'path' }
        parameters = @{ type = 'dict'; default = @{} }
        read_only = @{ type = 'bool'; default = $false }
        timeout = @{ type = 'int'; default = 60 }
    }
    mutually_exclusive = @(, @('query', 'path'))
    required_one_of = @(, @('query', 'path'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec, @(Get-MssqlSpec))
$ErrorActionPreference = 'Stop'

$script = $module.Params.query
if ($module.Params.path) {
    if (-not (Test-Path -LiteralPath $module.Params.path -PathType Leaf)) {
        $module.FailJson("There is no file $($module.Params.path) on the host")
    }
    $script = [IO.File]::ReadAllText($module.Params.path)
}

$module.Result.changed = -not $module.Params.read_only
$module.Result.results = @()
if ($module.CheckMode -and -not $module.Params.read_only) {
    $module.ExitJson()
}

# GO is not SQL. Clients split the script at each line that has nothing else.
$batches = [Regex]::Split($script, '(?im)^[ \t]*GO[ \t]*(?:--.*)?\r?$') | Where-Object { $_.Trim() }

$connection = Connect-Mssql -Module $module -Database $module.Params.database
$results = New-Object -TypeName System.Collections.Generic.List[Object]
$number = 0
try {
    foreach ($batch in $batches) {
        $number++
        $arguments = @{
            Connection = $connection
            Query = $batch
            Parameters = $module.Params.parameters
            Timeout = $module.Params.timeout
        }
        $sets = Invoke-MssqlQuery @arguments -AllResultSets
        foreach ($set in $sets) { $results.Add($set) }
    }
}
catch {
    $module.FailJson("Batch $number failed: $(Get-MssqlError -ErrorRecord $_)", $_)
}
finally {
    $connection.Close()
}

$module.Result.results = $results.ToArray()
$module.ExitJson()
