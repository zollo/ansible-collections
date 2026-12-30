# Creates two disks on an iSCSI target, connects the server to them and formats them.
Set-Service -Name MSiSCSI -StartupType Automatic
Start-Service -Name MSiSCSI

# The target refuses connections from its own server, unless this is set.
$null = New-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\iSCSI Target' -Name AllowLoopBack -Value 1 -PropertyType DWord -Force
Restart-Service -Name WinTarget
$address = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object PrefixOrigin -NE WellKnown | Select-Object -First 1).IPAddress
$null = New-IscsiServerTarget -TargetName cluster -InitiatorIds "IPAddress:$address"
foreach ($name in 'quorum', 'data') {
    $null = New-IscsiVirtualDisk -Path "C:\iscsi\$name.vhdx" -SizeBytes 1GB
    Add-IscsiVirtualDiskTargetMapping -TargetName cluster -Path "C:\iscsi\$name.vhdx"
}
$null = New-IscsiTargetPortal -TargetPortalAddress $address
$null = Get-IscsiTarget | Connect-IscsiTarget -IsPersistent $true
Start-Sleep -Seconds 5

$disks = @(Get-Disk | Where-Object BusType -EQ iSCSI | Sort-Object -Property Number)
$letters = 'Q', 'S'
$Ansible.Result = @(
    foreach ($index in 0, 1) {
        $disk = $disks[$index]
        $disk | Set-Disk -IsOffline $false
        $disk | Set-Disk -IsReadOnly $false
        $disk | Initialize-Disk -PartitionStyle GPT
        $null = $disk | New-Partition -UseMaximumSize -DriveLetter $letters[$index] | Format-Volume -FileSystem NTFS
        @{ id = $disk.UniqueId }
    }
)
