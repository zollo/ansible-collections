#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        scope_id = @{ type = 'str' }
        ip = @{ type = 'str' }
        mac = @{ type = 'str' }
        type = @{ type = 'str'; choices = 'all', 'lease', 'reservation'; default = 'all' }
        computer_name = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$scopeId = $module.Params.scope_id
$ip = $module.Params.ip
# Windows writes a client ID as 00-00-5e-00-53-01. Accept any separator.
$mac = $module.Params.mac -replace '[^0-9A-Fa-f]'
if ($module.Params.mac -and -not $mac) {
    $module.FailJson("mac must contain hexadecimal digits, not '$($module.Params.mac)'")
}
$server = @{}
if ($module.Params.computer_name) { $server.ComputerName = $module.Params.computer_name }

try {
    Import-Module -Name DhcpServer
    $leases = Get-DhcpServerv4Scope @server |
        Where-Object { -not $scopeId -or $_.ScopeId.IPAddressToString -eq $scopeId } |
        ForEach-Object { Get-DhcpServerv4Lease -ScopeId $_.ScopeId -AllLeases @server }

    $module.Result.leases = @(
        foreach ($lease in $leases) {
            $type = if ($lease.AddressState -like '*Reservation*') { 'reservation' } else { 'lease' }
            if ($module.Params.type -notin 'all', $type) { continue }
            if ($ip -and $lease.IPAddress.IPAddressToString -ne $ip) { continue }
            if ($mac -and ($lease.ClientId -replace '-') -ne $mac) { continue }
            @{
                type = $type
                ip = $lease.IPAddress.IPAddressToString
                mac = $lease.ClientId
                scope_id = $lease.ScopeId.IPAddressToString
                hostname = $lease.HostName
                description = $lease.Description
                address_state = $lease.AddressState
                expires = if ($lease.LeaseExpiryTime) { $lease.LeaseExpiryTime.ToUniversalTime().ToString('o') }
            }
        }
    )
}
catch {
    $module.FailJson("Failed to read the DHCP leases: $_", $_)
}

$module.ExitJson()
