# Sets the disks, the networks and the quorum of the failover cluster that this server is a node of.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Object[]]$Disks,
    [Object[]]$Networks,
    [Collections.IDictionary]$Quorum
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
if ($Ansible.CheckMode -and -not (Test-Path -LiteralPath HKLM:\Cluster)) {
    # The cluster is pending.
    return
}

foreach ($disk in $Disks) {
    if (Get-ClusterResource | Where-Object { $_.Name -eq $disk.name -and $_.ResourceType -eq 'Physical Disk' }) { continue }

    $available = Get-ClusterAvailableDisk | Where-Object { $_.Id -eq $disk.unique_id }
    if (-not $available) {
        $number = (Get-Disk | Where-Object UniqueId -EQ $disk.unique_id).Number
        if ($null -ne $number) { $available = Get-ClusterAvailableDisk | Where-Object Number -EQ $number }
    }
    if (-not $available) { throw "The cluster cannot use a disk with the unique ID $($disk.unique_id)" }
    $Ansible.Changed = $true
    if (-not $Ansible.CheckMode) {
        $resource = $available | Add-ClusterDisk
        $resource.Name = $disk.name
    }
}

foreach ($wanted in $Networks) {
    $network = Get-ClusterNetwork | Where-Object { $_.Address -eq $wanted.address }
    if (-not $network) { throw "The cluster has no network with the address $($wanted.address)" }
    foreach ($entry in @(('name', 'Name'), ('role', 'Role'), ('metric', 'Metric'))) {
        $option, $property = $entry
        if ($null -ne $wanted.$option -and [String]$network.$property -ne [String]$wanted.$option) {
            $Ansible.Changed = $true
            if (-not $Ansible.CheckMode) { $network.$property = $wanted.$option }
        }
    }
}

if ($Quorum.Count) {
    $witness = (Get-ClusterQuorum).QuorumResource
    $current = 'none'
    $resource = ''
    if ($witness) {
        switch ([String]$witness.ResourceType) {
            'File Share Witness' {
                $current = 'file_share'
                $resource = ($witness | Get-ClusterParameter -Name SharePath).Value
            }
            'Cloud Witness' { $current = 'cloud' }
            default {
                $current = 'disk'
                $resource = $witness.Name
            }
        }
    }
    if ($current -ne $Quorum.type -or ($Quorum.type -ne 'none' -and $resource -ne $Quorum.resource)) {
        $Ansible.Changed = $true
        if (-not $Ansible.CheckMode) {
            switch ($Quorum.type) {
                none { $null = Set-ClusterQuorum -NoWitness }
                disk { $null = Set-ClusterQuorum -DiskWitness $Quorum.resource }
                file_share { $null = Set-ClusterQuorum -FileShareWitness $Quorum.resource }
            }
        }
    }
}
