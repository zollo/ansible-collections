#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        path = @{ type = 'path'; required = $true }
    }
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$path = $module.Params.path
if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    $module.FailJson("There is no file at '$path'")
}

# Windows Installer has no type library, so PowerShell can only reach its members by name.
Function Invoke-ComMethod {
    Param ($Object, [String]$Name, [Object[]]$Arguments, [Reflection.BindingFlags]$Kind = 'InvokeMethod')
    $Object.GetType().InvokeMember($Name, $Kind, $null, $Object, $Arguments)
}

$objects = [Collections.Generic.List[Object]]::new()
$properties = @{}
try {
    $installer = New-Object -ComObject WindowsInstaller.Installer
    $objects.Add($installer)
    $readOnly = 0
    $database = Invoke-ComMethod -Object $installer -Name OpenDatabase -Arguments $path, $readOnly
    $objects.Add($database)
    $view = Invoke-ComMethod -Object $database -Name OpenView -Arguments 'SELECT `Property`, `Value` FROM `Property`'
    $objects.Add($view)
    $null = Invoke-ComMethod -Object $view -Name Execute
    while ($record = Invoke-ComMethod -Object $view -Name Fetch) {
        $objects.Add($record)
        $name = Invoke-ComMethod -Object $record -Name StringData -Arguments 1 -Kind GetProperty
        $properties.$name = Invoke-ComMethod -Object $record -Name StringData -Arguments 2 -Kind GetProperty
    }
    $null = Invoke-ComMethod -Object $view -Name Close
}
catch {
    $module.FailJson("Failed to read the MSI package '$path': $_", $_)
}
finally {
    # Otherwise the file stays locked until the process ends.
    $objects.Reverse()
    foreach ($object in $objects) { $null = [Runtime.InteropServices.Marshal]::ReleaseComObject($object) }
}

$module.Result.properties = $properties
$module.ExitJson()
