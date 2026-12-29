# Creates a failover cluster on this node when there is none, and adds the nodes that it does not have yet.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Parameter(Mandatory)][String]$Name,
    [Parameter(Mandatory)][String[]]$Nodes,
    [String[]]$Addresses,
    [String[]]$IgnoredNetworks,
    [String]$AccessPoint,
    [Bool]$Validate
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
if ($Ansible.CheckMode -and -not (Get-Command -Name Get-Cluster -ErrorAction SilentlyContinue)) {
    # The installation is pending.
    return
}

# A node of a cluster has its configuration in this key.
$cluster = if (Test-Path -LiteralPath HKLM:\Cluster) { Get-Cluster }
if ($cluster -and $cluster.Name -ne $Name) {
    throw "This server is already a node of the cluster $($cluster.Name)"
}

$members = @(if ($cluster) { (Get-ClusterNode).Name })
$missing = @($Nodes | Where-Object { $_ -notin $members })
if (-not $missing) { return }

$Ansible.Changed = $true
if ($Ansible.CheckMode) { return }

if ($Validate) {
    # Without the storage tests on a running cluster, because they take its disks offline.
    $test = @{ Node = @($members + $missing); WarningAction = 'SilentlyContinue' }
    if ($cluster) { $test.Ignore = 'Storage' }
    $report = Test-Cluster @test
    [Xml]$results = Get-Content -LiteralPath ($report.FullName -replace '\.\w+$', '.xml') -ErrorAction SilentlyContinue
    $failed = @(
        $results.Report.Channel.Channel |
            Where-Object { $_.Type -ne 'Summary' -and $_.Result.Value.'#cdata-section' -match 'Fail' } |
            ForEach-Object { $_.Title.Value.'#cdata-section' }
    )
    if ($failed) { throw "The validation failed for: $($failed -join ', '). See $($report.FullName)" }
}

if (-not $cluster) {
    $new = @{ Name = $Name; Node = $missing; NoStorage = $true; AdministrativeAccessPoint = $AccessPoint }
    if ($Addresses) { $new.StaticAddress = $Addresses }
    if ($IgnoredNetworks) { $new.IgnoreNetwork = $IgnoredNetworks }
    $null = New-Cluster @new -WarningAction SilentlyContinue
}
else {
    $null = Add-ClusterNode -Name $missing -NoStorage -WarningAction SilentlyContinue
}
