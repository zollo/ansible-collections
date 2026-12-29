# zollo.mssql.mssql_server

Install Microsoft SQL Server on Windows from its installation media, or remove it.

## Requirements

- The installation media, unpacked in a folder that the host can read
- Access to the PowerShell Gallery from the host, or the `SqlServerDsc` PowerShell module already installed
- The `ansible.windows` collection, which is installed with `zollo.mssql`

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `mssql_server_state` | `present` | `present` or `absent` |
| `mssql_server_instance_name` | `MSSQLSERVER` | Name of the instance |
| `mssql_server_source_path` | | Folder with the installation media. Required to install |
| `mssql_server_features` | `[SQLENGINE]` | Features to install |
| `mssql_server_collation` | `SQL_Latin1_General_CP1_CI_AS` | Default collation |
| `mssql_server_sysadmins` | `[BUILTIN\Administrators]` | Windows accounts that become administrators |
| `mssql_server_sa_password` | | Turns on SQL Server authentication, with this password for `sa` |
| `mssql_server_service_account` | | Account for the services. Setup creates virtual accounts without it |
| `mssql_server_service_password` | | Password of that account |
| `mssql_server_data_path` | | Default folder for data files |
| `mssql_server_log_path` | | Default folder for log files |
| `mssql_server_backup_path` | | Default folder for backups |
| `mssql_server_tempdb_path` | | Folder for tempdb |
| `mssql_server_update_path` | | Folder with a cumulative update to install too |
| `mssql_server_tcp_port` | `1433` | TCP port |
| `mssql_server_reboot_timeout` | `1800` | Seconds to wait for a restart |
| `mssql_server_setup_options` | `{}` | More options for the `SqlSetup` resource of `SqlServerDsc` |
| `mssql_server_powershell_modules` | `SqlServerDsc`, `dbatools` | PowerShell modules to install, with their exact versions |

## Example

```yaml
- name: Install SQL Server
  hosts: sql_servers
  gather_facts: false
  roles:
    - role: zollo.mssql.mssql_server
      vars:
        mssql_server_source_path: \\files.example.com\media\sql2022
        mssql_server_service_account: EXAMPLE\svc-sql
        mssql_server_service_password: "{{ vault_sql_service_password }}"
        mssql_server_sysadmins: [EXAMPLE\dbas]
        mssql_server_data_path: M:\Data
        mssql_server_log_path: L:\Log
        mssql_server_backup_path: W:\Backup
        mssql_server_tempdb_path: T:\TempDB
```

A failover cluster instance needs options that this role only passes on, and which are not tested:

```yaml
mssql_server_setup_options:
  Action: InstallFailoverCluster # AddNode on the other nodes
  FailoverClusterNetworkName: SQL01
  FailoverClusterIPAddress: [192.0.2.20]
```

## Good to know

- Most variables only apply to a new instance. The role does not move folders or change accounts later. It does set the TCP
  port each time, which applies after the next restart of the service.
- The role restarts Windows when setup asks for that.
- The role does not open the firewall or create accounts and service principal names. Use `community.windows.win_firewall_rule`,
  `microsoft.ad.user` and `lowlydba.sqlserver.spn`.

The role is idempotent. It supports check mode, except on a host without `SqlServerDsc`, where Windows cannot check
the instance. To roll back, run it with `mssql_server_state: absent`, which keeps the
database files. It deletes the files of tempdb in `mssql_server_tempdb_path`, because they would block a new installation. Do
not share that folder between instances.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
