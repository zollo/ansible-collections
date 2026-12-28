#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        name = @{ type = 'str' }
        type = @{ type = 'str'; choices = 'primary', 'secondary', 'stub', 'forwarder' }
        computer_name = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
$type = $module.Params.type
$server = @{}
if ($module.Params.computer_name) { $server.ComputerName = $module.Params.computer_name }

try {
    Import-Module -Name DnsServer
    $zones = Get-DnsServerZone @server |
        Where-Object { (-not $name -or $_.ZoneName -eq $name.TrimEnd('.')) -and (-not $type -or $_.ZoneType -eq $type) }

    $module.Result.zones = @(
        foreach ($zone in $zones) {
            @{
                name = $zone.ZoneName
                type = $zone.ZoneType.ToLowerInvariant()
                replication = if ($zone.IsDsIntegrated) { $zone.ReplicationScope.ToLowerInvariant() } else { 'none' }
                dynamic_update = if ($zone.DynamicUpdate) { $zone.DynamicUpdate.ToLowerInvariant() } else { $null }
                reverse_lookup = $zone.IsReverseLookupZone
                auto_created = $zone.IsAutoCreated
                paused = $zone.IsPaused
                shutdown = $zone.IsShutdown
                zone_file = $zone.ZoneFile
                dns_servers = @($zone.MasterServers | Where-Object { $_ } | ForEach-Object { $_.IPAddressToString })
                forwarder_timeout = $zone.ForwarderTimeout
            }
        }
    )
}
catch {
    $module.FailJson("Failed to read the DNS zones: $_", $_)
}

$module.ExitJson()
