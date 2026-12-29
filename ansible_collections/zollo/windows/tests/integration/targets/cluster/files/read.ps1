# Reads the state of the cluster that the test compares.
$Ansible.Changed = $false
$group = Get-ClusterGroup -Name files01
$network = Get-ClusterNetwork | Select-Object -First 1
$share = Get-SmbShare | Where-Object { $_.Name -eq 'Data' -and $_.ScopeName -eq 'files01' }
$Ansible.Result = @{
    name = (Get-Cluster).Name
    nodes = @((Get-ClusterNode).Name)
    disks = @(Get-ClusterResource | Where-Object ResourceType -EQ 'Physical Disk' | ForEach-Object Name | Sort-Object)
    witness = [String](Get-ClusterQuorum).QuorumResource
    group = "$($group.GroupType) $($group.State)"
    network = [String]$network.Address
    network_name = [String]$network.Name
    share = "$($share.Path) $($share.Description)"
    access = @(
        Get-SmbShareAccess -Name Data -ScopeName files01 | ForEach-Object { "$($_.AccountName) $($_.AccessRight)" } | Sort-Object
    )
}
