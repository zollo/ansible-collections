#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        name = @{ type = 'str' }
        site = @{ type = 'str' }
        domain_server = @{ type = 'str' }
        domain_username = @{ type = 'str' }
        domain_password = @{ type = 'str'; no_log = $true }
    }
    required_together = @(, @('domain_username', 'domain_password'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$name = $module.Params.name
$site = $module.Params.site
$connection = @{}
if ($module.Params.domain_server) { $connection.Server = $module.Params.domain_server }
if ($module.Params.domain_username) {
    $password = [Net.NetworkCredential]::new('', $module.Params.domain_password).SecurePassword
    $connection.Credential = [PSCredential]::new($module.Params.domain_username, $password)
}

try {
    Import-Module -Name ActiveDirectory
    $controllers = Get-ADDomainController -Filter * @connection |
        Where-Object { (-not $name -or $name -in $_.Name, $_.HostName) -and (-not $site -or $_.Site -eq $site) }

    $module.Result.domain_controllers = @(
        foreach ($controller in $controllers) {
            @{
                name = $controller.Name
                hostname = $controller.HostName
                domain = $controller.Domain
                forest = $controller.Forest
                site = $controller.Site
                ipv4_address = $controller.IPv4Address
                ipv6_address = $controller.IPv6Address
                operating_system = $controller.OperatingSystem
                operating_system_version = $controller.OperatingSystemVersion
                distinguished_name = $controller.ComputerObjectDN
                global_catalog = $controller.IsGlobalCatalog
                read_only = $controller.IsReadOnly
                ldap_port = $controller.LdapPort
                ssl_port = $controller.SslPort
                operation_master_roles = @($controller.OperationMasterRoles | ForEach-Object { [String]$_ })
            }
        }
    )
}
catch {
    $module.FailJson("Failed to read the domain controllers: $_", $_)
}

$module.ExitJson()
