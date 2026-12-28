# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

Function Get-DhcpScopeOption {
    <#
    .SYNOPSIS
    Returns the values of one option of a scope as strings, or an empty array when the scope does not set it.
    #>
    Param (
        [Parameter(Mandatory)][String]$ScopeId,
        [Parameter(Mandatory)][Int]$OptionId,
        [Hashtable]$Server = @{}
    )

    # -OptionId writes an error when the option is not set, so read all of them.
    $option = Get-DhcpServerv4OptionValue -ScopeId $ScopeId @Server -ErrorAction Stop |
        Where-Object OptionId -EQ $OptionId
    , [String[]]@($option.Value | Where-Object { $_ })
}

Function ConvertTo-DhcpScopeResult {
    <#
    .SYNOPSIS
    Converts a scope from Get-DhcpServerv4Scope to the dictionary that the modules return.
    #>
    Param (
        [Parameter(Mandatory)]$Scope,
        [Hashtable]$Server = @{}
    )

    $id = $Scope.ScopeId.IPAddressToString
    $exclusions = Get-DhcpServerv4ExclusionRange -ScopeId $id @Server -ErrorAction Stop
    @{
        scope_id = $id
        name = $Scope.Name
        description = [String]$Scope.Description
        active = $Scope.State -eq 'Active'
        subnet_mask = $Scope.SubnetMask.IPAddressToString
        start_range = $Scope.StartRange.IPAddressToString
        end_range = $Scope.EndRange.IPAddressToString
        lease_duration = [Int64]$Scope.LeaseDuration.TotalSeconds
        delay = [Int]$Scope.Delay
        exclusions = @(
            foreach ($range in $exclusions) {
                @{ start = $range.StartRange.IPAddressToString; end = $range.EndRange.IPAddressToString }
            }
        )
        router = Get-DhcpScopeOption -ScopeId $id -OptionId 3 -Server $Server
        dns_servers = Get-DhcpScopeOption -ScopeId $id -OptionId 6 -Server $Server
        dns_domain = [String](Get-DhcpScopeOption -ScopeId $id -OptionId 15 -Server $Server | Select-Object -First 1)
    }
}

Export-ModuleMember -Function ConvertTo-DhcpScopeResult
