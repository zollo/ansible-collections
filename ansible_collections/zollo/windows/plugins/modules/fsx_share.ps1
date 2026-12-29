#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        name = @{ type = 'str'; required = $true }
        path = @{ type = 'str' }
        description = @{ type = 'str' }
        full_access = @{ type = 'list'; elements = 'str' }
        change_access = @{ type = 'list'; elements = 'str' }
        read_access = @{ type = 'list'; elements = 'str' }
        no_access = @{ type = 'list'; elements = 'str' }
        folder_enumeration_mode = @{ type = 'str'; choices = 'AccessBased', 'Unrestricted' }
        caching_mode = @{ type = 'str'; choices = 'BranchCache', 'Documents', 'Manual', 'None', 'Programs' }
        concurrent_user_limit = @{ type = 'int' }
        continuously_available = @{ type = 'bool' }
        encrypt = @{ type = 'bool' }
        endpoint = @{ type = 'str'; required = $true }
        username = @{ type = 'str'; required = $true }
        password = @{ type = 'str'; required = $true; no_log = $true }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
$password = [Net.NetworkCredential]::new('', $module.Params.password).SecurePassword
$credential = [PSCredential]::new($module.Params.username, $password)
$remote = @{
    ComputerName = $module.Params.endpoint
    Credential = $credential
    ConfigurationName = 'FSxRemoteAdmin'
}

# The settings that the file system can change after it created the share.
$settings = @{}
foreach ($entry in @(
        ('description', 'Description'), ('folder_enumeration_mode', 'FolderEnumerationMode'),
        ('caching_mode', 'CachingMode'), ('concurrent_user_limit', 'ConcurrentUserLimit'),
        ('continuously_available', 'ContinuouslyAvailable'), ('encrypt', 'EncryptData')
    )) {
    $option, $parameter = $entry
    if ($null -ne $module.Params.$option) { $settings.$parameter = $module.Params.$option }
}

# The access lists that the task sets, by the way in which Windows names the entries.
$access = [Ordered]@{}
foreach ($entry in @(('full_access', 'Full'), ('change_access', 'Change'), ('read_access', 'Read'), ('no_access', 'Deny'))) {
    $option, $kind = $entry
    if ($null -ne $module.Params.$option) { $access.$kind = @($module.Params.$option) }
}

# The file system returns full names, such as NT AUTHORITY\Authenticated Users, so compare the SIDs.
Function ConvertTo-Sid([String]$Account) {
    try { [Security.Principal.NTAccount]::new($Account).Translate([Security.Principal.SecurityIdentifier]).Value }
    catch { $Account.ToLowerInvariant() }
}

# Enumerations can arrive as numbers, because the types of the file system are not known on this host.
$enumerations = @{
    AccessControlType = 'Allow', 'Deny'
    AccessRight = 'Full', 'Change', 'Read', 'Custom'
    CachingMode = 'None', 'Manual', 'Documents', 'Programs', 'BranchCache'
    FolderEnumerationMode = 'AccessBased', 'Unrestricted'
}
Function Get-Text($Object, [String]$Property) {
    $value = [String]$Object.$Property
    if ($enumerations.ContainsKey($Property) -and $value -match '^\d+$') { $enumerations.$Property[[Int]$value] }
    else { $value }
}

try { $before = Invoke-Command @remote -ScriptBlock { Get-FSxSmbShare } | Where-Object Name -EQ $name }
catch { $module.FailJson("Failed to read the file shares of $($remote.ComputerName): $_", $_) }

if ($module.Params.state -eq 'absent') {
    if ($before) {
        $module.Result.changed = $true
        if (-not $module.CheckMode) {
            try { Invoke-Command @remote -ScriptBlock { Remove-FSxSmbShare -Name $Using:name -Confirm:$False } | Out-Null }
            catch { $module.FailJson("Failed to remove the file share ${name}: $_", $_) }
        }
    }
    $module.ExitJson()
}

if (-not $before) {
    if (-not $module.Params.path) { $module.FailJson("The file share $name does not exist. To create it, set: path") }
    $module.Result.changed = $true
    if (-not $module.CheckMode) {
        $new = $settings.Clone()
        $new.Name = $name
        $new.Path = $module.Params.path
        foreach ($entry in @(('Full', 'FullAccess'), ('Change', 'ChangeAccess'), ('Read', 'ReadAccess'), ('Deny', 'NoAccess'))) {
            $kind, $parameter = $entry
            if ($access.$kind) { $new.$parameter = $access.$kind }
        }
        try { Invoke-Command @remote -ScriptBlock { New-FSxSmbShare -Credential $Using:credential @Using:new } | Out-Null }
        catch { $module.FailJson("Failed to create the file share ${name}: $_", $_) }
    }
    $module.ExitJson()
}

if ($module.Params.path -and $before.Path.TrimEnd('\') -ne $module.Params.path.TrimEnd('\')) {
    $module.FailJson("The file share $name has the path $($before.Path), which cannot change. Remove the share first")
}

$changes = @{}
foreach ($key in $settings.Keys) {
    if ((Get-Text $before $key) -cne [String]$settings.$key) { $changes.$key = $settings.$key }
}

$revoke = @()
$grant = @()
if ($access.Count) {
    try { $entries = @(Invoke-Command @remote -ScriptBlock { Get-FSxSmbShareAccess -Name $Using:name }) }
    catch { $module.FailJson("Failed to read the access to the file share ${name}: $_", $_) }
    foreach ($kind in $access.Keys) {
        $current = @(
            $entries | Where-Object {
                if ($kind -eq 'Deny') { (Get-Text $_ 'AccessControlType') -eq 'Deny' }
                else { (Get-Text $_ 'AccessControlType') -eq 'Allow' -and (Get-Text $_ 'AccessRight') -eq $kind }
            } | ForEach-Object { [String]$_.AccountName }
        )
        $currentSids = @($current | ForEach-Object { ConvertTo-Sid $_ })
        $wantedSids = @($access.$kind | ForEach-Object { ConvertTo-Sid $_ })
        $revoke += @($current | Where-Object { (ConvertTo-Sid $_) -notin $wantedSids } | ForEach-Object { @{ kind = $kind; account = $_ } })
        $grant += @($access.$kind | Where-Object { (ConvertTo-Sid $_) -notin $currentSids } | ForEach-Object { @{ kind = $kind; account = $_ } })
    }
}

$module.Result.changed = $changes.Count -gt 0 -or $revoke.Count -gt 0 -or $grant.Count -gt 0

if ($module.Result.changed -and -not $module.CheckMode) {
    try {
        if ($changes.Count) {
            $changes.Name = $name
            Invoke-Command @remote -ScriptBlock { Set-FSxSmbShare @Using:changes -Confirm:$False } | Out-Null
        }
        # Revoke first, because an account has one entry and a new right would replace the old one.
        foreach ($entry in $revoke) {
            $set = @{ Name = $name; AccountName = $entry.account }
            if ($entry.kind -eq 'Deny') { Invoke-Command @remote -ScriptBlock { Unblock-FSxSmbShareAccess @Using:set -Confirm:$False } | Out-Null }
            else { Invoke-Command @remote -ScriptBlock { Revoke-FSxSmbShareAccess @Using:set -Confirm:$False } | Out-Null }
        }
        foreach ($entry in $grant) {
            $set = @{ Name = $name; AccountName = $entry.account }
            if ($entry.kind -eq 'Deny') { Invoke-Command @remote -ScriptBlock { Block-FSxSmbShareAccess @Using:set -Confirm:$False } | Out-Null }
            else {
                $set.AccessRight = $entry.kind
                Invoke-Command @remote -ScriptBlock { Grant-FSxSmbShareAccess @Using:set -Confirm:$False } | Out-Null
            }
        }
    }
    catch { $module.FailJson("Failed to change the file share ${name}: $_", $_) }
}

$module.ExitJson()
