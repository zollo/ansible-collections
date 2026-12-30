# Adds a file server to the failover cluster that this server is a node of, and shares folders on its disk.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Parameter(Mandatory)][String]$Name,
    [Parameter(Mandatory)][String]$Disk,
    [String[]]$Addresses,
    [Object[]]$Shares
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
if ($Ansible.CheckMode -and -not (Test-Path -LiteralPath HKLM:\Cluster)) {
    # The cluster is pending.
    return
}

$group = Get-ClusterGroup | Where-Object Name -EQ $Name
if (-not $group) {
    $Ansible.Changed = $true
    if ($Ansible.CheckMode) { return }
    $new = @{ Name = $Name; Storage = $Disk }
    if ($Addresses) { $new.StaticAddress = $Addresses }
    $group = Add-ClusterFileServerRole @new -WarningAction SilentlyContinue
}
elseif ($group.GroupType -ne 'FileServer') {
    throw "The cluster has a role with the name $Name that is not a file server"
}

# The shares need the file server online, which takes a moment after its creation.
if ([String](Get-ClusterGroup -Name $Name).State -ne 'Online') {
    $Ansible.Changed = $true
    if ($Ansible.CheckMode) { return }
    $group = Start-ClusterGroup -Name $Name -Wait 180 -WarningAction SilentlyContinue
    if ([String]$group.State -ne 'Online') {
        $offline = @(Get-ClusterGroup -Name $Name | Get-ClusterResource | Where-Object { [String]$_.State -ne 'Online' })
        throw "The file server $Name is $($group.State). These resources are not online: $($offline.Name -join ', ')"
    }
}
if (-not $Shares) { return }

# The disk and the shares are on the node that has the file server. Any node can manage them through CIM.
$owner = [String](Get-ClusterGroup -Name $Name).OwnerNode
$remote = @{}
if ($owner -ne $env:COMPUTERNAME) { $remote.CimSession = New-CimSession -ComputerName $owner }

foreach ($share in $Shares) {
    $wanted = @{}
    foreach ($entry in @(('full', 'Full'), ('change', 'Change'), ('read', 'Read'))) {
        $option, $right = $entry
        foreach ($account in $share.$option) {
            $sid = [Security.Principal.NTAccount]::new($account).Translate([Security.Principal.SecurityIdentifier])
            $wanted[$sid.Translate([Security.Principal.NTAccount]).Value] = $right
        }
    }

    $current = Get-SmbShare @remote | Where-Object { $_.Name -eq $share.name -and $_.ScopeName -eq $Name }
    if ($current -and $current.Path -ne $share.path) {
        throw "The share $($share.name) has the path $($current.Path), which cannot change. Remove the share first"
    }
    if (-not $current) {
        $Ansible.Changed = $true
        if ($Ansible.CheckMode) { continue }
        $folder = @{ ScriptBlock = { param($Path) $null = New-Item -Path $Path -ItemType Directory -Force }; ArgumentList = $share.path }
        if ($remote.Count) { $folder.ComputerName = $owner }
        Invoke-Command @folder
        $new = @{ Name = $share.name; Path = $share.path; ScopeName = $Name; Description = [String]$share.description }
        foreach ($right in 'Full', 'Change', 'Read') {
            $accounts = @($wanted.Keys | Where-Object { $wanted[$_] -eq $right })
            if ($accounts) { $new["${right}Access"] = $accounts }
        }
        $null = New-SmbShare @new @remote
        continue
    }

    $id = @{ Name = $share.name; ScopeName = $Name; Force = $true }
    if ([String]$current.Description -cne [String]$share.description) {
        $Ansible.Changed = $true
        if (-not $Ansible.CheckMode) { $null = Set-SmbShare -Description ([String]$share.description) @id @remote }
    }
    $access = @(Get-SmbShareAccess -Name $share.name -ScopeName $Name @remote)
    foreach ($entry in $access) {
        if (-not $wanted.ContainsKey($entry.AccountName) -and $entry.AccessControlType -eq 'Allow') {
            $Ansible.Changed = $true
            if (-not $Ansible.CheckMode) { $null = Revoke-SmbShareAccess -AccountName $entry.AccountName @id @remote }
        }
    }
    foreach ($account in $wanted.Keys) {
        if (-not ($access | Where-Object { $_.AccountName -eq $account -and [String]$_.AccessRight -eq $wanted[$account] })) {
            $Ansible.Changed = $true
            if (-not $Ansible.CheckMode) { $null = Grant-SmbShareAccess -AccountName $account -AccessRight $wanted[$account] @id @remote }
        }
    }
}
