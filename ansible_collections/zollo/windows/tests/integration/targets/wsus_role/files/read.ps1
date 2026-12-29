# Reads the settings of the WSUS server that the test compares.
$Ansible.Changed = $false
Import-Module -Name WebAdministration
$server = Get-WsusServer
$configuration = $server.GetConfiguration()
$subscription = $server.GetSubscription()
$email = $server.GetEmailNotificationConfiguration()
$Ansible.Result = @{
    source = if ($configuration.SyncFromMicrosoftUpdate) { 'Microsoft' } else {
        "$($configuration.UpstreamWsusServerName) $($configuration.UpstreamWsusServerPortNumber) $($configuration.IsReplicaServer)"
    }
    languages = @($configuration.GetEnabledUpdateLanguages() | Sort-Object)
    targeting = [String]$configuration.TargetingMode
    schedule = "$($subscription.SynchronizeAutomatically) $($subscription.SynchronizeAutomaticallyTimeOfDay) $($subscription.NumberOfSynchronizationsPerDay)"
    groups = @($server.GetComputerTargetGroups() | ForEach-Object Name)
    email = "$($email.SmtpHostName) $($email.SenderDisplayName) $($email.SenderEmailAddress)"
    queue = (Get-ItemProperty -LiteralPath IIS:\AppPools\WsusPool -Name queueLength).Value
    classifications = @($subscription.GetUpdateClassifications() | ForEach-Object Title | Sort-Object)
    # Some products are in the list twice, on different levels, with the same title.
    products = @($subscription.GetUpdateCategories() | ForEach-Object Title | Sort-Object -Unique)
    rules = @(
        $server.GetInstallApprovalRules() | ForEach-Object {
            $parts = @(
                $_.Name
                $_.Enabled
                ($_.GetUpdateClassifications() | ForEach-Object Title) -join ','
                ($_.GetCategories() | ForEach-Object Title | Sort-Object -Unique) -join ','
                ($_.GetComputerTargetGroups() | ForEach-Object Name) -join ','
            )
            $parts -join ' | '
        }
    )
}
