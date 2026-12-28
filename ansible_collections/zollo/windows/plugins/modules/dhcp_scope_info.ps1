#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.windows.plugins.module_utils._Dhcp

$spec = @{
    options = @{
        scope_id = @{ type = 'str' }
        computer_name = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$scopeId = $module.Params.scope_id
$server = @{}
if ($module.Params.computer_name) { $server.ComputerName = $module.Params.computer_name }

try {
    Import-Module -Name DhcpServer
    $module.Result.scopes = @(
        Get-DhcpServerv4Scope @server |
            Where-Object { -not $scopeId -or $_.ScopeId.IPAddressToString -eq $scopeId } |
            ForEach-Object { ConvertTo-DhcpScopeResult -Scope $_ -Server $server }
    )
}
catch {
    $module.FailJson("Failed to read the DHCP scopes: $_", $_)
}

$module.ExitJson()
