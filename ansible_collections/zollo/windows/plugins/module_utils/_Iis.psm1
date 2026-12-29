# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

Function Get-IisConfigurationPath {
    <#
    .SYNOPSIS
    Returns the configuration path of a site or an application, or of the whole server when there is no name.
    #>
    Param ([String]$Site)

    $server = 'MACHINE/WEBROOT/APPHOST'
    if (-not $Site) { return $server }

    $name = $Site -replace '\\', '/'
    if (-not (Get-Website | Where-Object Name -EQ ($name -split '/')[0])) {
        throw "There is no website with the name '$(($name -split '/')[0])'"
    }
    if (-not (Test-Path -LiteralPath "IIS:\Sites\$($name -replace '/', '\')")) {
        throw "There is no application or folder with the path '$name'"
    }
    "$server/$name"
}

Function Get-IisMimeType {
    <#
    .SYNOPSIS
    Returns the MIME types that apply to a configuration path, with the ones that it inherits.
    #>
    Param ([Parameter(Mandatory)][String]$Path)

    $collection = @{ PSPath = $Path; Filter = 'system.webServer/staticContent'; Name = 'Collection' }
    foreach ($entry in Get-WebConfigurationProperty @collection -ErrorAction Stop) {
        @{ extension = $entry.fileExtension; mime_type = $entry.mimeType }
    }
}

Function ConvertTo-IisExtension {
    <#
    .SYNOPSIS
    Adds the dot that IIS expects before a file extension.
    #>
    Param ([Parameter(Mandatory)][String]$Extension)

    if ($Extension.StartsWith('.')) { $Extension } else { ".$Extension" }
}

Export-ModuleMember -Function ConvertTo-IisExtension, Get-IisConfigurationPath, Get-IisMimeType
