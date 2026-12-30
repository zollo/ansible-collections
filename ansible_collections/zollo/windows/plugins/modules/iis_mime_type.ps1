#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.windows.plugins.module_utils._Iis

$spec = @{
    options = @{
        extension = @{ type = 'str'; required = $true }
        mime_type = @{ type = 'str' }
        site = @{ type = 'str' }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
    }
    required_if = @(, @('state', 'present', @(, 'mime_type')))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$mimeType = $module.Params.mime_type
if ($module.Params.state -eq 'present' -and $mimeType -notmatch '^[^/\\\s]+/[^/\\\s]') {
    $module.FailJson("mime_type must have the form type/subtype, not '$mimeType'")
}

try {
    Import-Module -Name WebAdministration
    $extension = ConvertTo-IisExtension $module.Params.extension
    $path = Get-IisConfigurationPath $module.Params.site
    $before = Get-IisMimeType $path | Where-Object { $_.extension -eq $extension } | Select-Object -First 1
}
catch { $module.FailJson("Failed to read the MIME types: $_", $_) }

$module.Diff.before = if ($before) { $before } else { @{} }
$module.Diff.after = $module.Diff.before
$collection = @{ PSPath = $path; Filter = 'system.webServer/staticContent'; Name = 'Collection' }

try {
    if ($module.Params.state -eq 'absent') {
        if ($before) {
            $module.Result.changed = $true
            $module.Diff.after = @{}
            if (-not $module.CheckMode) {
                Remove-WebConfigurationProperty @collection -AtElement @{ fileExtension = $before.extension }
            }
        }
    }
    elseif (-not $before -or $before.mime_type -ne $mimeType) {
        $module.Result.changed = $true
        $module.Diff.after = @{ extension = $extension; mime_type = $mimeType }
        if (-not $module.CheckMode) {
            # A site cannot add an extension that it inherits, so remove that first.
            if ($before) { Remove-WebConfigurationProperty @collection -AtElement @{ fileExtension = $before.extension } }
            Add-WebConfigurationProperty @collection -Value @{ fileExtension = $extension; mimeType = $mimeType }
        }
    }
}
catch { $module.FailJson("Failed to change the MIME type of ${extension}: $_", $_) }

$module.ExitJson()
