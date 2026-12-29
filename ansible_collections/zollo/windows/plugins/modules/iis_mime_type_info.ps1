#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.windows.plugins.module_utils._Iis

$spec = @{
    options = @{
        extension = @{ type = 'str' }
        mime_type = @{ type = 'str' }
        site = @{ type = 'str' }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$extension = if ($module.Params.extension) { ConvertTo-IisExtension $module.Params.extension }
$mimeType = $module.Params.mime_type

try {
    Import-Module -Name WebAdministration
    $module.Result.mime_types = @(
        Get-IisMimeType (Get-IisConfigurationPath $module.Params.site) |
            Where-Object { (-not $extension -or $_.extension -eq $extension) -and (-not $mimeType -or $_.mime_type -eq $mimeType) }
    )
}
catch { $module.FailJson("Failed to read the MIME types: $_", $_) }

$module.ExitJson()
