# Let Ansible connect over WinRM, from outside the subnet of the virtual machine too.
Enable-PSRemoting -Force -SkipNetworkProfileCheck
Get-NetFirewallRule -Name 'WINRM-HTTP-In-TCP*' | Set-NetFirewallRule -Profile Any -RemoteAddress Any -Enabled True

# Without this, an administrator who is not built in only gets a limited token over the network.
$policies = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
Set-ItemProperty -Path $policies -Name LocalAccountTokenFilterPolicy -Value 1 -Type DWord

# Updates would restart the server during a test.
Set-Service -Name wuauserv -StartupType Disabled
