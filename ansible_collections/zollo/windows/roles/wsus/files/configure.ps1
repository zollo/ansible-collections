# Sets the options of a WSUS server that differ from the parameters.
[CmdletBinding(SupportsShouldProcess)]
param (
    [String]$UpstreamServer,
    [Int]$UpstreamPort,
    [Bool]$UpstreamTls,
    [Bool]$Replica,
    [String[]]$Languages,
    [Bool]$ClientSideTargeting,
    [Bool]$SyncAutomatically,
    [TimeSpan]$SyncTime,
    [Int]$SyncsPerDay,
    [String[]]$ComputerGroups,
    [Collections.IDictionary]$Email,
    [Int]$QueueLength,
    [Int]$PrivateMemory
)

# Ansible turns on WhatIf in check mode. The script looks at $Ansible.CheckMode instead.
$global:WhatIfPreference = $WhatIfPreference = $false

$Ansible.Changed = $false
if ($Ansible.CheckMode -and -not (Get-Command -Name Get-WsusServer -ErrorAction SilentlyContinue)) {
    # The installation is pending.
    return
}

# Sets the properties of an object that differ, and returns whether there were any.
function Set-Property($Target, [Collections.IDictionary]$Values) {
    $different = $false
    foreach ($name in $Values.Keys) {
        if ([String]$Target.$name -cne [String]$Values.$name) {
            $different = $true
            if (-not $Ansible.CheckMode) { $Target.$name = $Values.$name }
        }
    }
    $different
}

Import-Module -Name WebAdministration
$pool = 'IIS:\AppPools\WsusPool'
foreach ($entry in @(
        ('queueLength', $QueueLength),
        ('recycling.periodicRestart.privateMemory', $PrivateMemory),
        ('recycling.periodicRestart.time', [TimeSpan]::Zero),
        ('processModel.idleTimeout', [TimeSpan]::Zero),
        ('processModel.pingingEnabled', $false)
    )) {
    $name, $value = $entry
    $current = Get-ItemProperty -LiteralPath $pool -Name $name
    if ($current.PSObject.Properties.Name -contains 'Value') { $current = $current.Value }
    if ([String]$current -ne [String]$value) {
        $Ansible.Changed = $true
        if (-not $Ansible.CheckMode) { Set-ItemProperty -LiteralPath $pool -Name $name -Value $value }
    }
}
if ((Get-WebAppPoolState -Name WsusPool).Value -ne 'Started') {
    $Ansible.Changed = $true
    if (-not $Ansible.CheckMode) { Start-WebAppPool -Name WsusPool }
}

$server = Get-WsusServer
$configuration = $server.GetConfiguration()

$values = [Ordered]@{ SyncFromMicrosoftUpdate = -not $UpstreamServer }
if ($UpstreamServer) {
    $values.UpstreamWsusServerName = $UpstreamServer
    $values.UpstreamWsusServerPortNumber = $UpstreamPort
    $values.UpstreamWsusServerUseSsl = $UpstreamTls
}
$values.IsReplicaServer = $Replica
$values.TargetingMode = if ($ClientSideTargeting) { 'Client' } else { 'Server' }
$values.AllUpdateLanguagesEnabled = $false
$save = Set-Property $configuration $values

$current = @($configuration.GetEnabledUpdateLanguages() | Sort-Object) -join ','
if ($current -ne (@($Languages | Sort-Object) -join ',')) {
    $save = $true
    if (-not $Ansible.CheckMode) {
        $collection = [Collections.Specialized.StringCollection]::new()
        $collection.AddRange($Languages)
        $configuration.SetEnabledUpdateLanguages($collection)
    }
}
if ($save) {
    $Ansible.Changed = $true
    if (-not $Ansible.CheckMode) { $configuration.Save() }
}

$subscription = $server.GetSubscription()
$values = [Ordered]@{ SynchronizeAutomatically = $SyncAutomatically }
if ($SyncAutomatically) {
    # In UTC, as WSUS keeps it.
    $values.SynchronizeAutomaticallyTimeOfDay = $SyncTime
    $values.NumberOfSynchronizationsPerDay = $SyncsPerDay
}
if (Set-Property $subscription $values) {
    $Ansible.Changed = $true
    if (-not $Ansible.CheckMode) { $subscription.Save() }
}

$groups = @($server.GetComputerTargetGroups() | ForEach-Object { $_.Name })
foreach ($group in $ComputerGroups) {
    if ($group -notin $groups) {
        $Ansible.Changed = $true
        if (-not $Ansible.CheckMode) { $null = $server.CreateComputerTargetGroup($group) }
    }
}

if ($Email.Count) {
    $notification = $server.GetEmailNotificationConfiguration()
    $values = [Ordered]@{}
    foreach ($entry in @(
            ('smtp_host', 'SmtpHostName'), ('smtp_port', 'SmtpPort'), ('smtp_username', 'SmtpUserName'),
            ('sender_name', 'SenderDisplayName'), ('sender_address', 'SenderEmailAddress')
        )) {
        $option, $property = $entry
        if ($Email.Contains($option)) { $values.$property = $Email.$option }
    }
    if (Set-Property $notification $values) {
        $Ansible.Changed = $true
        if (-not $Ansible.CheckMode) { $notification.Save() }
    }
}
