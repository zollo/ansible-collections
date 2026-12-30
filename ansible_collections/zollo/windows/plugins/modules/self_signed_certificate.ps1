#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic

$spec = @{
    options = @{
        subject = @{ type = 'str' }
        dns_names = @{ type = 'list'; elements = 'str' }
        friendly_name = @{ type = 'str' }
        type = @{
            type = 'str'
            choices = 'CodeSigningCert', 'Custom', 'DocumentEncryptionCert', 'SSLServerAuthentication'
            default = 'SSLServerAuthentication'
        }
        store_location = @{ type = 'str'; choices = 'CurrentUser', 'LocalMachine'; default = 'LocalMachine' }
        valid_days = @{ type = 'int'; default = 365 }
        renew_days = @{ type = 'int'; default = 0 }
        provider = @{ type = 'str' }
        key_algorithm = @{ type = 'str' }
        key_length = @{ type = 'int'; no_log = $false }
        key_export_policy = @{ type = 'str'; choices = 'Exportable', 'ExportableEncrypted', 'NonExportable' }
        key_usages = @{
            type = 'list'
            elements = 'str'
            choices = @(
                'CertSign', 'CRLSign', 'DataEncipherment', 'DecipherOnly', 'DigitalSignature', 'EncipherOnly',
                'KeyAgreement', 'KeyEncipherment', 'NonRepudiation'
            )
        }
        hash_algorithm = @{ type = 'str' }
        text_extensions = @{ type = 'list'; elements = 'str' }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
    }
    required_one_of = @(, @('subject', 'dns_names'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$subject = $module.Params.subject
if (-not $subject) { $subject = $module.Params.dns_names | Select-Object -First 1 }
if (-not $subject) { $module.FailJson('subject and dns_names must not be empty') }
if ($subject -notmatch '=') { $subject = "CN=$subject" }
if ($module.Params.renew_days -ge $module.Params.valid_days) {
    $module.FailJson('renew_days must be smaller than valid_days, or every run would create a certificate')
}

# Write the name in the order and with the spaces that Windows shows it with, so that it compares as equal.
try { $subject = [Security.Cryptography.X509Certificates.X500DistinguishedName]::new($subject).Decode('Reversed') }
catch { $module.FailJson("The subject '$subject' is not a valid distinguished name", $_) }

$store = "Cert:\$($module.Params.store_location)\My"
$friendlyName = $module.Params.friendly_name

Function ConvertTo-Result($Certificate) {
    @{
        thumbprint = $Certificate.Thumbprint
        subject = $Certificate.Subject
        dns_names = [String[]]@($Certificate.DnsNameList | ForEach-Object { $_.Unicode })
        friendly_name = $Certificate.FriendlyName
        serial_number = $Certificate.SerialNumber
        valid_from = $Certificate.NotBefore.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        valid_to = $Certificate.NotAfter.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        path = "$store\$($Certificate.Thumbprint)"
    }
}

try {
    $existing = @(
        Get-ChildItem -LiteralPath $store |
            Where-Object { $_.Subject -eq $subject -and $_.Issuer -eq $subject } |
            Where-Object { $null -eq $friendlyName -or $_.FriendlyName -ceq $friendlyName } |
            Sort-Object -Property NotAfter -Descending
    )
}
catch { $module.FailJson("Failed to read the certificates in ${store}: $_", $_) }

if ($module.Params.state -eq 'absent') {
    $module.Result.changed = $existing.Count -gt 0
    if ($module.Result.changed -and -not $module.CheckMode) {
        try { $existing | ForEach-Object { Remove-Item -LiteralPath "$store\$($_.Thumbprint)" -DeleteKey } }
        catch { $module.FailJson("Failed to remove the certificate ${subject}: $_", $_) }
    }
    $module.ExitJson()
}

$current = $existing |
    Where-Object { $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date).AddDays($module.Params.renew_days) } |
    Select-Object -First 1
if ($current) {
    $module.Result.certificate = ConvertTo-Result $current
    $module.ExitJson()
}

$module.Result.changed = $true
if ($module.CheckMode) { $module.ExitJson() }

$new = @{
    Subject = $subject
    Type = $module.Params.type
    CertStoreLocation = $store
    NotAfter = (Get-Date).AddDays($module.Params.valid_days)
}
foreach ($entry in @(
        ('dns_names', 'DnsName'), ('friendly_name', 'FriendlyName'), ('provider', 'Provider'),
        ('key_algorithm', 'KeyAlgorithm'), ('key_length', 'KeyLength'), ('key_export_policy', 'KeyExportPolicy'),
        ('key_usages', 'KeyUsage'), ('hash_algorithm', 'HashAlgorithm'), ('text_extensions', 'TextExtension')
    )) {
    $option, $parameter = $entry
    if ($module.Params.$option) { $new.$parameter = $module.Params.$option }
}

try { $certificate = New-SelfSignedCertificate @new }
catch { $module.FailJson("Failed to create the certificate ${subject}: $_", $_) }

$module.Result.certificate = ConvertTo-Result $certificate
$module.ExitJson()
