# Removes the cluster and its iSCSI disks.
$ErrorActionPreference = 'SilentlyContinue'
# Remove-Cluster waits for a long time when a resource failed, so only reset this node.
Stop-Service -Name ClusSvc -Force
Clear-ClusterNode -Force
Get-IscsiTarget | Disconnect-IscsiTarget -Confirm:$false
Get-IscsiTargetPortal | Remove-IscsiTargetPortal -Confirm:$false
Remove-IscsiServerTarget -TargetName cluster
Get-IscsiVirtualDisk | Remove-IscsiVirtualDisk
Remove-Item -LiteralPath C:\iscsi -Recurse -Force
