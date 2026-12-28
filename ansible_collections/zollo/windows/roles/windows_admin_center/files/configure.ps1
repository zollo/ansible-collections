# Sets the port and the certificate of Windows Admin Center when they differ from the parameters.
[CmdletBinding(SupportsShouldProcess)]
param (
    [Parameter(Mandatory)][Int]$Port,
    [String]$Thumbprint,
    # Windows Admin Center has to load the certificate again, even when its name stays the same.
    [Bool]$Reload
)

# Ansible runs a script with SupportsShouldProcess in check mode too, and then turns on WhatIf. The Get
# commands of Windows Admin Center fail with WhatIf, so turn it off and look at $Ansible.CheckMode.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
$module = "$env:ProgramFiles\WindowsAdminCenter\PowerShellModules\Microsoft.WindowsAdminCenter.Configuration"
if (-not (Test-Path -LiteralPath $module)) {
    # Only possible in check mode, when the installation is pending.
    return
}
Import-Module -Name $module

$setPort = [Int](Get-WACHttpsPorts).WacPort -ne $Port
$setCertificate = $false
if ($Thumbprint) {
    $certificates = [Security.Cryptography.X509Certificates.X509Certificate2Collection]::new()
    Get-ChildItem -LiteralPath Cert:\LocalMachine\My | ForEach-Object { $null = $certificates.Add($_) }
    $certificate = $certificates.Find('FindByThumbprint', $Thumbprint, $false) | Select-Object -First 1
    if (-not $certificate) {
        throw "There is no certificate with the thumbprint $Thumbprint in Cert:\LocalMachine\My"
    }

    # Windows Admin Center only knows the name of its certificate. Of the certificates with that name it
    # takes the one that expires last, and it does not start when Windows trusts none of them.
    $name = $certificate.GetNameInfo('SimpleName', $false)
    $serverAuthentication = '1.3.6.1.5.5.7.3.1'
    $usable = @(
        $certificates.Find('FindBySubjectName', $name, $true) |
            Where-Object HasPrivateKey |
            Where-Object { -not $_.EnhancedKeyUsageList -or $serverAuthentication -in $_.EnhancedKeyUsageList.ObjectId } |
            Sort-Object -Property NotAfter -Descending
    )
    if ($certificate.Thumbprint -notin $usable.Thumbprint) {
        throw "The certificate $Thumbprint must be valid, trusted by Windows, for server authentication and with its private key"
    }
    if ($usable[0].Thumbprint -ne $certificate.Thumbprint) {
        throw "Windows Admin Center would use $($usable[0].Thumbprint), which has the same name as $Thumbprint and expires later"
    }
    $setCertificate = (Get-WACCertificateSubjectName) -ne $name
}

$Ansible.Changed = $setPort -or $setCertificate -or $Reload
if (-not $Ansible.Changed -or $Ansible.CheckMode) {
    return
}

# While the service runs, it can lock the file with these settings.
Stop-Service -Name WindowsAdminCenter
try {
    if ($setPort) {
        Set-WACHttpsPorts -WacPort $Port
        Register-WACFirewallRule -Port $Port
    }
    if ($setCertificate) {
        Set-WACCertificateSubjectName -Thumbprint $Thumbprint
    }
}
finally {
    Start-Service -Name WindowsAdminCenter
}
