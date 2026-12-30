# Removes the data of Docker. The layers of Windows images belong to other accounts, so take the ownership first.
[CmdletBinding(SupportsShouldProcess)]
param ([String]$Path = 'C:\ProgramData\docker')

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = Test-Path -LiteralPath $Path
if (-not $Ansible.Changed -or $Ansible.CheckMode) { return }

$null = & takeown.exe /F $Path /R /A /D Y 2>&1
$null = & icacls.exe $Path /grant '*S-1-5-32-544:(OI)(CI)F' /T /C /Q 2>&1
$null = & cmd.exe /c "rd /s /q `"$Path`"" 2>&1
if (Test-Path -LiteralPath $Path) { throw "Some of the files in $Path could not be removed" }
