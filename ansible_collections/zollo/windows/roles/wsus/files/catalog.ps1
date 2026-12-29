# Selects the products and classifications of a WSUS server, and sets its automatic approval rules.
param (
    [String[]]$Classifications,
    [String[]]$Products,
    [Object[]]$ApprovalRules,
    [Int]$Timeout
)

$Ansible.Changed = $false
$server = Get-WsusServer
$subscription = $server.GetSubscription()

# Returns the entries with these titles, or fails with the ones that WSUS does not know.
function Select-ByTitle([Object[]]$Entries, [String[]]$Titles, [String]$Kind) {
    $missing = @($Titles | Where-Object { $_ -notin $Entries.Title })
    if ($missing) { throw "WSUS does not know these ${Kind}: $($missing -join ', ')" }
    $Entries | Where-Object { $_.Title -in $Titles }
}

function Test-SameId([Object[]]$Left, [Object[]]$Right) {
    (@($Left | ForEach-Object { [String]$_.Id } | Sort-Object) -join ',') -eq
        (@($Right | ForEach-Object { [String]$_.Id } | Sort-Object) -join ',')
}

function ConvertTo-Collection([String]$Type, [Object[]]$Items) {
    $collection = New-Object -TypeName "Microsoft.UpdateServices.Administration.$Type"
    foreach ($item in $Items) { $null = $collection.Add($item) }
    , $collection
}

# A new server only knows a few old products, until it has synchronized its categories.
$categories = @($server.GetUpdateCategories())
$wanted = @($Products) + @($ApprovalRules | ForEach-Object { $_.products })
if (@($wanted | Where-Object { $_ -and $_ -notin $categories.Title })) {
    $Ansible.Changed = $true
    $deadline = (Get-Date).AddSeconds($Timeout)
    if ([String]$subscription.GetSynchronizationStatus() -eq 'NotProcessing') {
        $subscription.StartSynchronizationForCategoryOnly()
    }
    do {
        if ((Get-Date) -gt $deadline) { throw "WSUS did not download its categories in $Timeout seconds" }
        Start-Sleep -Seconds 10
    } while ([String]$subscription.GetSynchronizationStatus() -ne 'NotProcessing')

    $last = $subscription.GetLastSynchronizationInfo()
    if ([String]$last.Result -ne 'Succeeded') {
        throw "WSUS could not download its categories: $($last.Error) $($last.ErrorText)"
    }
    $categories = @($server.GetUpdateCategories())
    $subscription = $server.GetSubscription()
}

$allClassifications = @($server.GetUpdateClassifications())
$save = $false
$selected = @(Select-ByTitle -Entries $allClassifications -Titles $Classifications -Kind 'classifications')
if (-not (Test-SameId $selected @($subscription.GetUpdateClassifications()))) {
    $subscription.SetUpdateClassifications((ConvertTo-Collection 'UpdateClassificationCollection' $selected))
    $save = $true
}
$selected = @(Select-ByTitle -Entries $categories -Titles $Products -Kind 'products')
if (-not (Test-SameId $selected @($subscription.GetUpdateCategories()))) {
    $subscription.SetUpdateCategories((ConvertTo-Collection 'UpdateCategoryCollection' $selected))
    $save = $true
}
if ($save) {
    $subscription.Save()
    $Ansible.Changed = $true
}

$groups = @($server.GetComputerTargetGroups())
foreach ($wantedRule in $ApprovalRules) {
    $rule = $server.GetInstallApprovalRules() | Where-Object { $_.Name -eq $wantedRule.name } | Select-Object -First 1
    if ($wantedRule.state -eq 'absent') {
        if ($rule) {
            $server.DeleteInstallApprovalRule($rule.Id)
            $Ansible.Changed = $true
        }
        continue
    }

    $save = $false
    if (-not $rule) {
        $rule = $server.CreateInstallApprovalRule($wantedRule.name)
        $save = $true
    }

    $selected = @(Select-ByTitle -Entries $allClassifications -Titles $wantedRule.classifications -Kind 'classifications')
    if (-not (Test-SameId $selected @($rule.GetUpdateClassifications()))) {
        $rule.SetUpdateClassifications((ConvertTo-Collection 'UpdateClassificationCollection' $selected))
        $save = $true
    }
    # Without products, a rule is about all of them.
    $selected = @(if ($wantedRule.products) { Select-ByTitle -Entries $categories -Titles $wantedRule.products -Kind 'products' })
    if (-not (Test-SameId $selected @($rule.GetCategories()))) {
        $rule.SetCategories((ConvertTo-Collection 'UpdateCategoryCollection' $selected))
        $save = $true
    }
    $names = if ($wantedRule.groups) { $wantedRule.groups } else { 'All Computers' }
    $missing = @($names | Where-Object { $_ -notin $groups.Name })
    if ($missing) { throw "WSUS does not know these computer groups: $($missing -join ', ')" }
    $selected = @($groups | Where-Object { $_.Name -in $names })
    if (-not (Test-SameId $selected @($rule.GetComputerTargetGroups()))) {
        $rule.SetComputerTargetGroups((ConvertTo-Collection 'ComputerTargetGroupCollection' $selected))
        $save = $true
    }
    $enabled = $null -eq $wantedRule.enabled -or $wantedRule.enabled
    if ($rule.Enabled -ne $enabled) {
        $rule.Enabled = $enabled
        $save = $true
    }
    if ($save) {
        $rule.Save()
        $Ansible.Changed = $true
    }
}
