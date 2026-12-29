# zollo.mssql

Ansible collection for Microsoft SQL Server on Windows. It adds to `lowlydba.sqlserver` and `community.general`, and
does not repeat what they can do.

## Included content

| Module | Purpose |
| --- | --- |
| `zollo.mssql.query` | Run T-SQL and return the results |
| `zollo.mssql.instance_info` | Get the version, paths and settings of an instance |
| `zollo.mssql.database_info` | Get databases with their backups, users and log shipping role |
| `zollo.mssql.database_snapshot` | Create, remove and restore database snapshots |
| `zollo.mssql.database_snapshot_info` | Get database snapshots |
| `zollo.mssql.session` | End the sessions in a database |
| `zollo.mssql.session_info` | Get the sessions in a database |
| `zollo.mssql.backup_info` | Read the header of a backup file |
| `zollo.mssql.agent_job` | Run, stop, change and remove SQL Server Agent jobs |
| `zollo.mssql.agent_job_info` | Get jobs, and the scripts that create them |
| `zollo.mssql.log_shipping` | Set up and remove log shipping |
| `zollo.mssql.availability_group_info` | Get availability groups with their replicas and databases |
| `zollo.mssql.availability_group_sync` | Copy logins, jobs and other server objects to the secondary replicas |

| Role | Purpose |
| --- | --- |
| [`zollo.mssql.mssql_server`](roles/mssql_server/README.md) | Install and remove SQL Server |
| [`zollo.mssql.mssql_config`](roles/mssql_config/README.md) | Configure an instance with its logins, databases and users |

Run `ansible-doc zollo.mssql.query` for the options and examples of a module.

These modules in other collections do the related work:

| Task | Module |
| --- | --- |
| Run T-SQL from the control node, without a Windows host | `community.general.mssql_script` |
| Change a setting of `sp_configure` | `lowlydba.sqlserver.sp_configure` |
| Manage logins, databases and users | `lowlydba.sqlserver.login`, `lowlydba.sqlserver.database`, `lowlydba.sqlserver.user` |
| Back up and restore | `lowlydba.sqlserver.backup`, `lowlydba.sqlserver.restore` |
| Create jobs | `lowlydba.sqlserver.agent_job`, `lowlydba.sqlserver.agent_job_step`, `lowlydba.sqlserver.agent_job_schedule` |
| Set up availability groups | `lowlydba.sqlserver.hadr`, `lowlydba.sqlserver.availability_group`, `lowlydba.sqlserver.ag_listener` |
| Register service principal names | `lowlydba.sqlserver.spn` |

## Requirements

- ansible-core 2.20 or later
- The `ansible.windows` and `lowlydba.sqlserver` collections, which `ansible-galaxy` installs too
- On the Windows host: Windows PowerShell 5.1. The documentation of a module says when it needs `dbatools`, which the
  `mssql_server` role installs.

The modules connect to SQL Server from the Windows host where they run. That can be the server itself, or any other host
with access to it.

## Connection

The modules encrypt the connection and check the certificate of the server. SQL Server uses a self-signed certificate until
you install another one, so the modules fail until you set `trust_certificate`. Set the connection once for a play with
`module_defaults`:

```yaml
- name: Upgrade the sales database
  hosts: sql_servers
  gather_facts: false
  module_defaults:
    group/zollo.mssql.mssql:
      trust_certificate: true
  tasks:
    - name: Take a snapshot
      zollo.mssql.database_snapshot:
        database: Sales
        name: Sales_before_upgrade

    - name: Upgrade the database
      zollo.mssql.query:
        database: Sales
        path: C:\Scripts\upgrade.sql
```

Without `sql_username`, the modules use the Windows account of the task. For another server than the host itself, that
needs a connection that can pass on its credentials, such as CredSSP or Kerberos with delegation, or `become`.

## Installation

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/mssql"
```

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The collection is based on `ws1cs.db`, Copyright (c) 2019-2022 VMware, Inc., with
roles by Chander Joshi, Chris Gallagher and Xiao Shen.

Author: Joe Zollo ([@zollo](https://github.com/zollo))
