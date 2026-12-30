#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        name = @{ type = 'str'; required = $true }
        description = @{ type = 'str' }
        status = @{
            type = 'str'
            choices = 'all_disabled', 'all_enabled', 'computer_disabled', 'user_disabled'
        }
        registry_values = @{
            type = 'list'
            elements = 'dict'
            options = @{
                key = @{ type = 'str'; required = $true; no_log = $false }
                value_name = @{ type = 'str'; required = $true }
                type = @{
                    type = 'str'
                    choices = 'binary', 'dword', 'expandstring', 'multistring', 'qword', 'string'
                }
                value = @{ type = 'raw' }
                state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
            }
            required_if = @(, @('state', 'present', @('type', 'value')))
        }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
        domain = @{ type = 'str' }
        domain_server = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
$connection = @{}
if ($module.Params.domain) { $connection.Domain = $module.Params.domain }
if ($module.Params.domain_server) { $connection.Server = $module.Params.domain_server }
$statusNames = @{
    all_disabled = 'AllSettingsDisabled'
    all_enabled = 'AllSettingsEnabled'
    computer_disabled = 'ComputerSettingsDisabled'
    user_disabled = 'UserSettingsDisabled'
}

# Brings the data into the .NET type that Set-GPRegistryValue takes.
Function ConvertTo-RegistryData($Value, [String]$Type) {
    switch ($Type) {
        # Windows takes signed numbers, and people write large values as unsigned.
        dword {
            $number = [Convert]::ToInt64($Value)
            if ($number -lt [Int32]::MinValue -or $number -gt [UInt32]::MaxValue) { throw "$number does not fit in a dword" }
            [BitConverter]::ToInt32([BitConverter]::GetBytes($number), 0)
        }
        qword { [Convert]::ToInt64($Value) }
        multistring { , [String[]]@($Value) }
        binary {
            if ($Value -is [String]) { , [Byte[]]@($Value -split '[,\s]+' | Where-Object { $_ } | ForEach-Object { [Convert]::ToByte($_, 16) }) }
            else { , [Byte[]]@($Value) }
        }
        default { [String]$Value }
    }
}

# Compares values as text. The registry policy file can hold a string with its terminator.
Function ConvertTo-Text($Value) {
    @($Value | ForEach-Object { ([String]$_).TrimEnd([Char]0) }) -join "`n"
}

try {
    Import-Module -Name GroupPolicy
    $all = Get-GPO -All @connection
    $gpo = @($all | Where-Object DisplayName -EQ $name)
}
catch { $module.FailJson("Failed to read the Group Policy Objects: $_", $_) }

if ($gpo.Count -gt 1) { $module.FailJson("There are $($gpo.Count) Group Policy Objects with the name '$name'") }
$gpo = $gpo | Select-Object -First 1

$module.Diff.before = @{}
$module.Diff.after = @{}

if ($module.Params.state -eq 'absent') {
    if ($gpo) {
        $module.Result.changed = $true
        $module.Diff.before = @{ name = $gpo.DisplayName }
        if (-not $module.CheckMode) {
            try { Remove-GPO -Guid $gpo.Id @connection }
            catch { $module.FailJson("Failed to remove the Group Policy Object ${name}: $_", $_) }
        }
    }
    $module.ExitJson()
}

try {
    if (-not $gpo) {
        $module.Result.changed = $true
        if (-not $module.CheckMode) { $gpo = New-GPO -Name $name @connection }
    }
    else { $module.Diff.before.name = $gpo.DisplayName }
    $module.Diff.after.name = $name

    $comment = $module.Params.description
    if ($null -ne $comment) {
        $old = if ($gpo) { [String]$gpo.Description } else { '' }
        $module.Diff.before.description = $old
        $module.Diff.after.description = $comment
        if ($old -cne $comment) {
            $module.Result.changed = $true
            if (-not $module.CheckMode) { $gpo.Description = $comment }
        }
    }

    if ($module.Params.status) {
        $status = $statusNames[$module.Params.status]
        $old = if ($gpo) { [String]$gpo.GpoStatus } else { 'AllSettingsEnabled' }
        $module.Diff.before.status = $old
        $module.Diff.after.status = $status
        if ($old -ne $status) {
            $module.Result.changed = $true
            if (-not $module.CheckMode) { $gpo.GpoStatus = $status }
        }
    }

    $valuesBefore = @{}
    $valuesAfter = @{}
    foreach ($entry in $module.Params.registry_values) {
        $location = @{ Key = $entry.key; ValueName = $entry.value_name }
        $label = "$($entry.key)\$($entry.value_name)"
        $current = $null
        if ($gpo) {
            # The command has no other way to say that the value is not there.
            $current = Get-GPRegistryValue -Guid $gpo.Id @location @connection -ErrorAction SilentlyContinue |
                Where-Object PolicyState -EQ 'Set'
        }
        if ($current) { $valuesBefore.$label = "$($current.Type): $(ConvertTo-Text $current.Value)" }

        if ($entry.state -eq 'absent') {
            if ($current) {
                $module.Result.changed = $true
                if (-not $module.CheckMode) { $null = Remove-GPRegistryValue -Guid $gpo.Id @location @connection }
            }
            continue
        }

        try { $data = ConvertTo-RegistryData $entry.value $entry.type }
        catch { $module.FailJson("The value of $label is not valid for the type $($entry.type): $_", $_) }
        $valuesAfter.$label = "$($entry.type): $(ConvertTo-Text $data)"
        if (-not $current -or $valuesAfter.$label -cne "$(([String]$current.Type).ToLower()): $(ConvertTo-Text $current.Value)") {
            $module.Result.changed = $true
            if (-not $module.CheckMode) {
                $null = Set-GPRegistryValue -Guid $gpo.Id @location -Type $entry.type -Value $data @connection
            }
        }
    }
    if ($module.Params.registry_values) {
        $module.Diff.before.registry_values = $valuesBefore
        $module.Diff.after.registry_values = $valuesAfter
    }
}
catch { $module.FailJson("Failed to configure the Group Policy Object ${name}: $_", $_) }

if ($gpo) { $module.Result.guid = [String]$gpo.Id }
$module.ExitJson()
