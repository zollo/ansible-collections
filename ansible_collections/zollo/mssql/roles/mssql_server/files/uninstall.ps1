[CmdletBinding(SupportsShouldProcess)]
Param ([String]$InstanceName, [String]$TempdbPath)

$Ansible.Changed = $false
$Ansible.Result = @{ reboot_required = $false }
$root = 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server'

# Such as MSSQL16.REPORTS
$id = (Get-ItemProperty -LiteralPath "$root\Instance Names\SQL" -ErrorAction SilentlyContinue).$InstanceName
if (-not $id) { return }

$Ansible.Changed = $true
if (-not $PSCmdlet.ShouldProcess($InstanceName, 'Uninstall')) { return }

$major = [Regex]::Match($id, '^MSSQL(\d+)').Groups[1].Value
$folder = (Get-ItemProperty -LiteralPath "$root\${major}0\Bootstrap").BootstrapDir
$release = Get-ChildItem -LiteralPath $folder -Filter SQL* -Directory
$setup = $release | Get-ChildItem -Filter setup.exe | Select-Object -First 1
if (-not $setup) { throw "There is no setup.exe under $folder" }

$arguments = '/ACTION=Uninstall', '/Q', '/FEATURES=SQLENGINE', "/INSTANCENAME=$InstanceName"
$process = Start-Process -FilePath $setup.FullName -ArgumentList $arguments -Wait -PassThru
if ($process.ExitCode -notin 0, 3010) {
    throw "Setup failed with the exit code $($process.ExitCode). See the logs under ${folder}Log"
}

# Setup leaves these files, and refuses to install an instance where they are. They hold nothing to keep.
if ($TempdbPath -and (Test-Path -LiteralPath $TempdbPath)) {
    Get-ChildItem -LiteralPath $TempdbPath -File |
        Where-Object { $_.Name -match '^(tempdb.*\.[mn]df|templog.*\.ldf)$' } |
        Remove-Item -Force
}
$Ansible.Result.reboot_required = $process.ExitCode -eq 3010
