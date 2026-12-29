# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

Function Get-MssqlSpec {
    <#
    .SYNOPSIS
    Returns the options that every module uses to connect to SQL Server.
    #>
    @{
        options = @{
            sql_instance = @{ type = 'str'; default = 'localhost' }
            sql_username = @{ type = 'str' }
            sql_password = @{ type = 'str'; no_log = $true }
            encrypt = @{ type = 'bool'; default = $true }
            trust_certificate = @{ type = 'bool'; default = $false }
        }
        required_together = @(, @('sql_username', 'sql_password'))
    }
}

Function Get-MssqlError {
    <#
    .SYNOPSIS
    Returns the message of the error from SQL Server, without what PowerShell and Windows add around it.
    #>
    Param ([Parameter(Mandatory)]$ErrorRecord)

    $exception = $ErrorRecord.Exception
    while ($exception) {
        if ($exception -is [System.Data.SqlClient.SqlException]) { return $exception.Message }
        $exception = $exception.InnerException
    }
    $ErrorRecord.Exception.GetBaseException().Message
}

Function Connect-Mssql {
    <#
    .SYNOPSIS
    Returns an open connection to the instance that the options of the module name.
    #>
    Param (
        [Parameter(Mandatory)]$Module,
        [String]$Database = 'master'
    )

    $builder = New-Object -TypeName System.Data.SqlClient.SqlConnectionStringBuilder
    $builder['Data Source'] = $Module.Params.sql_instance
    $builder['Initial Catalog'] = $Database
    $builder['Application Name'] = 'zollo.mssql'
    $builder['Encrypt'] = $Module.Params.encrypt
    $builder['TrustServerCertificate'] = $Module.Params.trust_certificate
    # A pooled connection would stay open in the process, and block a restore of its database.
    $builder['Pooling'] = $false
    if ($Module.Params.sql_username) {
        $builder['User ID'] = $Module.Params.sql_username
        $builder['Password'] = $Module.Params.sql_password
    }
    else {
        $builder['Integrated Security'] = $true
    }

    $connection = New-Object -TypeName System.Data.SqlClient.SqlConnection -ArgumentList $builder.ConnectionString
    try {
        $connection.Open()
    }
    catch {
        $reason = Get-MssqlError -ErrorRecord $_
        $Module.FailJson("Failed to connect to the SQL Server instance $($Module.Params.sql_instance): $reason", $_)
    }
    $connection
}

Function ConvertFrom-SqlValue {
    <#
    .SYNOPSIS
    Converts a value from SQL Server to one that JSON can hold.
    #>
    Param ($Value)

    if ($null -eq $Value -or $Value -is [DBNull]) { return $null }
    if ($Value -is [DateTime]) { return $Value.ToString('s') }
    if ($Value -is [DateTimeOffset]) { return $Value.ToString('o') }
    if ($Value -is [Byte[]]) { return [Convert]::ToBase64String($Value) }
    if ($Value -is [Guid] -or $Value -is [TimeSpan]) { return $Value.ToString() }
    if ($Value -is [ValueType] -or $Value -is [String]) { return $Value }
    $Value.ToString()
}

Function Invoke-MssqlQuery {
    <#
    .SYNOPSIS
    Runs one batch and returns the rows of its first result set as dictionaries.

    .PARAMETER AllResultSets
    Returns one array of rows for each result set instead.
    #>
    Param (
        [Parameter(Mandatory)][System.Data.SqlClient.SqlConnection]$Connection,
        [Parameter(Mandatory)][String]$Query,
        [System.Collections.IDictionary]$Parameters = @{},
        [Int]$Timeout = 60,
        [Switch]$AllResultSets
    )

    $command = $Connection.CreateCommand()
    $command.CommandText = $Query
    $command.CommandTimeout = $Timeout
    foreach ($name in $Parameters.Keys) {
        $value = $Parameters[$name]
        if ($null -eq $value) { $value = [DBNull]::Value }
        $null = $command.Parameters.AddWithValue("@$name", $value)
    }

    $sets = New-Object -TypeName System.Collections.Generic.List[Object]
    $reader = $command.ExecuteReader()
    try {
        do {
            if (-not $reader.FieldCount) { continue }
            $rows = New-Object -TypeName System.Collections.Generic.List[Object]
            while ($reader.Read()) {
                # Unlike @{}, this tells apart columns that only differ in case.
                $row = New-Object -TypeName 'System.Collections.Generic.Dictionary[String, Object]'
                for ($i = 0; $i -lt $reader.FieldCount; $i++) {
                    $column = $reader.GetName($i)
                    if (-not $column -or $row.ContainsKey($column)) { $column = "column$($i + 1)" }
                    $row[$column] = ConvertFrom-SqlValue -Value $reader.GetValue($i)
                }
                $rows.Add($row)
            }
            $sets.Add($rows.ToArray())
        } while ($reader.NextResult())
    }
    finally {
        $reader.Close()
    }

    if ($AllResultSets) { return , $sets.ToArray() }
    if ($sets.Count) { $sets[0] }
}

Function ConvertTo-SqlName {
    <#
    .SYNOPSIS
    Quotes a name for places where SQL Server takes no parameter.
    #>
    Param ([Parameter(Mandatory)][String]$Name)

    '[{0}]' -f $Name.Replace(']', ']]')
}

Function ConvertTo-SqlString {
    <#
    .SYNOPSIS
    Quotes a string for places where SQL Server takes no parameter.
    #>
    Param ([Parameter(Mandatory)][AllowEmptyString()][String]$Value)

    "N'{0}'" -f $Value.Replace("'", "''")
}

Function Import-DbatoolsModule {
    <#
    .SYNOPSIS
    Loads dbatools and gives its connections the encryption settings of the module.
    #>
    Param ([Parameter(Mandatory)]$Module)

    try {
        Import-Module -Name dbatools -MinimumVersion 2.0.0 -ErrorAction Stop
    }
    catch {
        $Module.FailJson("This needs the PowerShell module dbatools 2.0.0 or later on the host: $_", $_)
    }
    # Without -Register, this only applies to the current process.
    $null = Set-DbatoolsConfig -FullName sql.connection.encrypt -Value $Module.Params.encrypt
    $null = Set-DbatoolsConfig -FullName sql.connection.trustcert -Value $Module.Params.trust_certificate
}

Function Get-MssqlCredential {
    <#
    .SYNOPSIS
    Returns a credential for dbatools, or nothing when there is no user name.
    #>
    [Diagnostics.CodeAnalysis.SuppressMessageAttribute(
        'PSAvoidUsingPlainTextForPassword', '', Justification = 'Ansible passes the password as text'
    )]
    [Diagnostics.CodeAnalysis.SuppressMessageAttribute(
        'PSAvoidUsingUsernameAndPasswordParams', '', Justification = 'This creates the credential'
    )]
    Param ([String]$Username, [String]$Password)

    if (-not $Username) { return }
    $secure = New-Object -TypeName System.Security.SecureString
    foreach ($character in $Password.ToCharArray()) { $secure.AppendChar($character) }
    New-Object -TypeName System.Management.Automation.PSCredential -ArgumentList $Username, $secure
}

$exports = @(
    'Connect-Mssql', 'ConvertTo-SqlName', 'ConvertTo-SqlString', 'Get-MssqlCredential', 'Get-MssqlError',
    'Get-MssqlSpec', 'Import-DbatoolsModule', 'Invoke-MssqlQuery'
)
Export-ModuleMember -Function $exports
