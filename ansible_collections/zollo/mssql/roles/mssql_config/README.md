# zollo.mssql.mssql_config

Configure an instance of Microsoft SQL Server, with its logins, databases and users.

## Requirements

- SQL Server on the host itself
- The `dbatools` PowerShell module on the host and, for trace flags, `SqlServerDsc`. The
  [`mssql_server`](../mssql_server/README.md) role installs both.
- The `ansible.windows` and `lowlydba.sqlserver` collections, which are installed with `zollo.mssql`

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `mssql_config_instance_name` | `MSSQLSERVER` | Name of the instance |
| `mssql_config_sql_username` | | Login for SQL Server authentication, instead of the account of the tasks |
| `mssql_config_sql_password` | | Password of that login |
| `mssql_config_trust_certificate` | `true` | Accept a certificate that the host does not trust |
| `mssql_config_settings` | `{}` | Settings of `sp_configure`, by the names of `Get-DbaSpConfigure` |
| `mssql_config_max_memory_percent` | | Part of the memory that SQL Server may use |
| `mssql_config_trace_flags` | | Complete list of the trace flags to start with |
| `mssql_config_restart` | `false` | Restart SQL Server when the trace flags change |
| `mssql_config_error_log_count` | `6` | Old error logs to keep |
| `mssql_config_telemetry` | `true` | Send usage data and errors to Microsoft |
| `mssql_config_logins` | `[]` | Logins: `name`, `password`, `enabled`, `password_policy`, `password_expiration`, `server_roles`, `state` |
| `mssql_config_databases` | `[]` | Databases: `name`, `owner`, `recovery_model`, `compatibility`, `data_path`, `log_path`, `state` |
| `mssql_config_users` | `[]` | Users: `name`, `database`, `login`, `default_schema`, `roles`, `state` |

## Example

```yaml
- name: Configure SQL Server
  hosts: sql_servers
  gather_facts: false
  roles:
    - role: zollo.mssql.mssql_config
      vars:
        mssql_config_max_memory_percent: 80
        mssql_config_settings:
          MaxDegreeOfParallelism: 8
          CostThresholdForParallelism: 50
          OptimizeAdhocWorkloads: 1
          DefaultBackupCompression: 1
        mssql_config_trace_flags: [3226]
        mssql_config_telemetry: false
        mssql_config_logins:
          - name: EXAMPLE\sales-app
        mssql_config_databases:
          - name: Sales
            recovery_model: Full
        mssql_config_users:
          - name: EXAMPLE\sales-app
            database: Sales
            roles: [db_datareader, db_datawriter]
```

## Good to know

- `mssql_config_trust_certificate` changes the settings of `dbatools` for the account that runs the tasks, and the role does
  not change them back.
- The role sets the password of a login only when it creates the login.
- A database with `state: absent` is deleted with its data.

The role is idempotent and supports check mode when the databases of its users exist. It has no rollback, so set the
earlier values to go back.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
