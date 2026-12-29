# The commands of the endpoint FSxRemoteAdmin that the module uses, for the shares of this server.
Import-Module -Name SmbShare
$commands = @(
    'Get-SmbShare', 'New-SmbShare', 'Set-SmbShare', 'Remove-SmbShare', 'Get-SmbShareAccess',
    'Grant-SmbShareAccess', 'Revoke-SmbShareAccess', 'Block-SmbShareAccess', 'Unblock-SmbShareAccess'
)
foreach ($command in $commands) {
    $metadata = [Management.Automation.CommandMetadata]::new((Get-Command -Name $command))
    $body = [Management.Automation.ProxyCommand]::Create($metadata)
    if ($command -eq 'New-SmbShare') {
        # FSx also takes the credential of the caller, to look accounts up.
        $body = $body -replace '(?s)param\(', "param(`n    [PSCredential]`$Credential,`n"
        $body = $body -replace '\$wrappedCmd =', "`$null = `$PSBoundParameters.Remove('Credential')`n        `$wrappedCmd ="
    }
    Set-Item -LiteralPath "Function:\Global:$($command -replace '-Smb', '-FSxSmb')" -Value $body
}
