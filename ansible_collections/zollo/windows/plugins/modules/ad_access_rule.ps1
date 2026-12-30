#!powershell

# Copyright: (c) 2018, Jordan Borean (@jborean93), for win_ad_dacl, which this module is based on
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        path = @{ type = 'str'; required = $true }
        rules = @{
            type = 'list'
            elements = 'dict'
            required = $true
            options = @{
                account = @{ type = 'str'; required = $true }
                rights = @{ type = 'list'; elements = 'str'; required = $true }
                access = @{ type = 'str'; choices = 'allow', 'deny'; default = 'allow' }
                inheritance = @{
                    type = 'str'
                    choices = 'All', 'Children', 'Descendents', 'None', 'SelfAndChildren'
                    default = 'None'
                }
                object_type = @{ type = 'str' }
                inherited_object_type = @{ type = 'str' }
            }
        }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
        domain_server = @{ type = 'str' }
        domain_username = @{ type = 'str' }
        domain_password = @{ type = 'str'; no_log = $true }
    }
    required_together = @(, @('domain_username', 'domain_password'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$path = $module.Params.path
$state = $module.Params.state
$connection = @{}
if ($module.Params.domain_server) { $connection.Server = $module.Params.domain_server }
if ($module.Params.domain_username) {
    $password = [Net.NetworkCredential]::new('', $module.Params.domain_password).SecurePassword
    $connection.Credential = [PSCredential]::new($module.Params.domain_username, $password)
}

Function ConvertTo-Sid([String]$Account) {
    try { return [Security.Principal.SecurityIdentifier]::new($Account) }
    catch [ArgumentException] { $null = $_ }  # Not a SID, so look the name up.

    try { [Security.Principal.NTAccount]::new($Account).Translate([Security.Principal.SecurityIdentifier]) }
    catch { $module.FailJson("There is no account with the name '$Account'", $_) }
}

# Classes and attributes have their GUID in the schema, and extended rights have it in the configuration.
Function ConvertTo-ObjectGuid([String]$Name) {
    $guid = [Guid]::Empty
    if (-not $Name -or [Guid]::TryParse($Name, [ref]$guid)) { return $guid }

    $value = $Name -replace '\\', '\5c' -replace '\*', '\2a' -replace '\(', '\28' -replace '\)', '\29'
    $search = @{
        SearchBase = $root.schemaNamingContext
        LDAPFilter = "(&(schemaIDGUID=*)(|(name=$value)(lDAPDisplayName=$value)))"
        Properties = 'schemaIDGUID'
    }
    $found = @(Get-ADObject @search @connection)
    if ($found) { return [Guid]::new([Byte[]]$found[0].schemaIDGUID) }

    $search = @{
        SearchBase = "CN=Extended-Rights,$($root.configurationNamingContext)"
        LDAPFilter = "(&(objectClass=controlAccessRight)(|(name=$value)(displayName=$value)))"
        Properties = 'rightsGuid'
    }
    $found = @(Get-ADObject @search @connection)
    if ($found) { return [Guid]$found[0].rightsGuid }

    $module.FailJson("There is no class, attribute or extended right with the name '$Name'")
}

Function Get-MatchingRule($Descriptor, $Rule) {
    $Descriptor.GetAccessRules($true, $false, [Security.Principal.SecurityIdentifier]) | Where-Object {
        $_.IdentityReference -eq $Rule.IdentityReference -and
        $_.AccessControlType -eq $Rule.AccessControlType -and
        $_.InheritanceType -eq $Rule.InheritanceType -and
        $_.ObjectType -eq $Rule.ObjectType -and
        $_.InheritedObjectType -eq $Rule.InheritedObjectType
    }
}

Function Get-DaclText($Descriptor) {
    $Descriptor.GetSecurityDescriptorSddlForm('Access')
}

try {
    Import-Module -Name ActiveDirectory
    $root = Get-ADRootDSE @connection
    $object = Get-ADObject -Identity $path -Properties nTSecurityDescriptor @connection
}
catch {
    $module.FailJson("Failed to read the Active Directory object ${path}: $_", $_)
}

$descriptor = $object.nTSecurityDescriptor
$module.Diff.before = Get-DaclText $descriptor

foreach ($entry in $module.Params.rules) {
    try { $rights = [DirectoryServices.ActiveDirectoryRights]($entry.rights -join ', ') }
    catch {
        $valid = [Enum]::GetNames([DirectoryServices.ActiveDirectoryRights]) -join ', '
        $module.FailJson("The rights '$($entry.rights -join ', ')' are not valid. Use some of: $valid", $_)
    }

    # Windows only keeps the class that inherits the rule when there is inheritance.
    $inheritedType = if ($entry.inheritance -eq 'None') { [Guid]::Empty } else { ConvertTo-ObjectGuid $entry.inherited_object_type }
    $rule = [DirectoryServices.ActiveDirectoryAccessRule]::new(
        (ConvertTo-Sid $entry.account),
        $rights,
        [Security.AccessControl.AccessControlType]$entry.access,
        (ConvertTo-ObjectGuid $entry.object_type),
        [DirectoryServices.ActiveDirectorySecurityInheritance]$entry.inheritance,
        $inheritedType
    )

    # Windows merges rules that only differ in their rights, so look at the rights of all of them together.
    $current = [DirectoryServices.ActiveDirectoryRights]0
    Get-MatchingRule $descriptor $rule | ForEach-Object { $current = $current -bor $_.ActiveDirectoryRights }

    if ($state -eq 'present' -and ($current -band $rights) -ne $rights) {
        $descriptor.AddAccessRule($rule)
        $module.Result.changed = $true
    }
    elseif ($state -eq 'absent' -and ($current -band $rights) -ne 0) {
        $null = $descriptor.RemoveAccessRule($rule)
        $module.Result.changed = $true
    }
}

$module.Diff.after = Get-DaclText $descriptor
$module.Result.distinguished_name = $object.DistinguishedName

if ($module.Result.changed -and -not $module.CheckMode) {
    try { Set-ADObject -Identity $object.ObjectGUID -Replace @{ nTSecurityDescriptor = $descriptor } @connection }
    catch { $module.FailJson("Failed to change the access rules of ${path}: $_", $_) }
}

$module.ExitJson()
