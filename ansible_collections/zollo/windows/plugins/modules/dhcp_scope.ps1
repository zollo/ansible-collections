#!powershell

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

#AnsibleRequires -CSharpUtil Ansible.Basic
#AnsibleRequires -PowerShell ansible_collections.zollo.windows.plugins.module_utils._Dhcp

$spec = @{
    options = @{
        scope_id = @{ type = 'str'; required = $true }
        name = @{ type = 'str' }
        description = @{ type = 'str' }
        subnet_mask = @{ type = 'str' }
        start_range = @{ type = 'str' }
        end_range = @{ type = 'str' }
        active = @{ type = 'bool' }
        lease_duration = @{ type = 'int' }
        delay = @{ type = 'int' }
        exclusions = @{
            type = 'list'
            elements = 'dict'
            options = @{
                start = @{ type = 'str'; required = $true }
                end = @{ type = 'str'; required = $true }
            }
        }
        router = @{ type = 'list'; elements = 'str' }
        dns_servers = @{ type = 'list'; elements = 'str' }
        dns_domain = @{ type = 'str' }
        state = @{ type = 'str'; choices = 'absent', 'present'; default = 'present' }
        computer_name = @{ type = 'str' }
    }
    required_together = @(, @('start_range', 'end_range'))
    supports_check_mode = $true
}

$module = [Ansible.Basic.AnsibleModule]::Create($args, $spec)
$ErrorActionPreference = 'Stop'

$server = @{}
if ($module.Params.computer_name) { $server.ComputerName = $module.Params.computer_name }

# Bring addresses into the form that the server returns, so that they compare as equal.
Function ConvertTo-Address([String]$Address, [String]$Option) {
    $parsed = $null
    if (-not [Net.IPAddress]::TryParse($Address, [ref]$parsed) -or $parsed.AddressFamily -ne 'InterNetwork') {
        $module.FailJson("$Option must be an IPv4 address, not '$Address'")
    }
    $parsed.IPAddressToString
}

Function Get-Scope {
    $scope = Get-DhcpServerv4Scope @server | Where-Object { $_.ScopeId.IPAddressToString -eq $scopeId }
    if ($scope) { ConvertTo-DhcpScopeResult -Scope $scope -Server $server }
}

Function Get-RangeKey($Ranges) {
    @($Ranges | ForEach-Object { "$($_.start)-$($_.end)" } | Sort-Object)
}

$scopeId = ConvertTo-Address $module.Params.scope_id 'scope_id'

# The settings that the task asks for. Everything else stays as it is.
$wanted = @{}
foreach ($option in 'name', 'description', 'active', 'lease_duration', 'delay', 'dns_domain') {
    if ($null -ne $module.Params.$option) { $wanted.$option = $module.Params.$option }
}
foreach ($option in 'subnet_mask', 'start_range', 'end_range') {
    if ($null -ne $module.Params.$option) { $wanted.$option = ConvertTo-Address $module.Params.$option $option }
}
foreach ($option in 'router', 'dns_servers') {
    if ($null -ne $module.Params.$option) {
        $wanted.$option = [String[]]@($module.Params.$option | ForEach-Object { ConvertTo-Address $_ $option })
    }
}
if ($null -ne $module.Params.exclusions) {
    $wanted.exclusions = @(
        foreach ($range in $module.Params.exclusions) {
            @{
                start = ConvertTo-Address $range.start 'exclusions.start'
                end = ConvertTo-Address $range.end 'exclusions.end'
            }
        }
    )
}

try {
    Import-Module -Name DhcpServer
    $before = Get-Scope
}
catch {
    $module.FailJson("Failed to read the DHCP scope ${scopeId}: $_", $_)
}

$module.Diff.before = if ($before) { $before } else { @{} }

if ($module.Params.state -eq 'absent') {
    $module.Diff.after = @{}
    if ($before) {
        $module.Result.changed = $true
        if (-not $module.CheckMode) {
            try { Remove-DhcpServerv4Scope -ScopeId $scopeId -Force @server }
            catch { $module.FailJson("Failed to remove the DHCP scope ${scopeId}: $_", $_) }
        }
    }
    $module.ExitJson()
}

if (-not $before) {
    $missing = 'name', 'subnet_mask', 'start_range', 'end_range' | Where-Object { -not $wanted.$_ }
    if ($missing) {
        $module.FailJson("The DHCP scope $scopeId does not exist. To create it, set: $($missing -join ', ')")
    }
    if (-not $wanted.ContainsKey('active')) { $wanted.active = $true }
}
elseif ($wanted.subnet_mask -and $wanted.subnet_mask -ne $before.subnet_mask) {
    $module.FailJson(
        "The DHCP scope $scopeId has the subnet mask $($before.subnet_mask), which Windows cannot change. " +
        "Remove the scope first to create it with $($wanted.subnet_mask)"
    )
}

# Compare as strings, because order matters for routers and DNS servers but not for exclusions.
$changes = @(
    foreach ($option in $wanted.Keys) {
        if ($option -eq 'exclusions') {
            $new = (Get-RangeKey $wanted.exclusions) -join ','
            $old = (Get-RangeKey $before.exclusions) -join ','
        }
        else {
            $new = $wanted.$option -join ','
            $old = $before.$option -join ','
        }
        if (-not $before -or $new -cne $old) { $option }
    }
)

$module.Result.changed = $changes.Count -gt 0

if ($module.Result.changed -and -not $module.CheckMode) {
    try {
        if (-not $before) {
            # Stays inactive until it is complete, so that no client gets a lease with half of the settings.
            $new = @{
                Name = $wanted.name
                SubnetMask = $wanted.subnet_mask
                StartRange = $wanted.start_range
                EndRange = $wanted.end_range
                State = 'InActive'
            }
            Add-DhcpServerv4Scope @new @server
        }

        $set = @{}
        if ('name' -in $changes) { $set.Name = $wanted.name }
        if ('description' -in $changes) { $set.Description = $wanted.description }
        if ('delay' -in $changes) { $set.Delay = $wanted.delay }
        if ('lease_duration' -in $changes) { $set.LeaseDuration = [TimeSpan]::FromSeconds($wanted.lease_duration) }
        if ('start_range' -in $changes -or 'end_range' -in $changes) {
            $set.StartRange = $wanted.start_range
            $set.EndRange = $wanted.end_range
        }
        if ($set.Count) { Set-DhcpServerv4Scope -ScopeId $scopeId @set @server }

        if ('exclusions' -in $changes) {
            $new = Get-RangeKey $wanted.exclusions
            $old = Get-RangeKey $before.exclusions
            foreach ($range in $before.exclusions) {
                if ("$($range.start)-$($range.end)" -notin $new) {
                    Remove-DhcpServerv4ExclusionRange -ScopeId $scopeId -StartRange $range.start -EndRange $range.end @server
                }
            }
            foreach ($range in $wanted.exclusions) {
                if ("$($range.start)-$($range.end)" -notin $old) {
                    Add-DhcpServerv4ExclusionRange -ScopeId $scopeId -StartRange $range.start -EndRange $range.end @server
                }
            }
        }

        foreach ($entry in @(('router', 3), ('dns_servers', 6), ('dns_domain', 15))) {
            $option, $id = $entry
            if ($option -notin $changes) { continue }
            if ($wanted.$option) {
                # -Force skips the check that a DNS server answers, which would make the result depend on the network.
                Set-DhcpServerv4OptionValue -ScopeId $scopeId -OptionId $id -Value $wanted.$option -Force @server
            }
            elseif ($before.$option) {
                Remove-DhcpServerv4OptionValue -ScopeId $scopeId -OptionId $id @server
            }
        }

        if ('active' -in $changes) {
            $state = if ($wanted.active) { 'Active' } else { 'InActive' }
            Set-DhcpServerv4Scope -ScopeId $scopeId -State $state @server
        }
        $after = Get-Scope
    }
    catch {
        $module.FailJson("Failed to configure the DHCP scope ${scopeId}: $_", $_)
    }
}
else {
    $after = @{ scope_id = $scopeId }
    foreach ($source in $before, $wanted) {
        if ($source) { foreach ($key in $source.Keys) { $after.$key = $source.$key } }
    }
}

$module.Diff.after = $after
$module.Result.scope = $after
$module.ExitJson()
