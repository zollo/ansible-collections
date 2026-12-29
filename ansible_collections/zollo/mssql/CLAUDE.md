# zollo.mssql

Content for Microsoft SQL Server on Windows hosts. It wraps no SDK, so the parts about SDKs and authentication in the
`CLAUDE.md` at the repository root do not apply here. The other conventions and commands do.

- Check `lowlydba.sqlserver` and `community.general` before you add a module, and do not repeat what they have.
- A module is a `.ps1` file with the code and a `.yml` file with the documentation. It has to run in Windows
  PowerShell 5.1.
- Take the connection options from `Get-MssqlSpec` in `plugins/module_utils/_Mssql.psm1`, and document them with the
  `zollo.mssql.connection` fragment. Add the module to the action group in `meta/runtime.yml`.
- Use T-SQL through `Invoke-MssqlQuery`, which needs nothing on the host. Only use `dbatools` for what is hard in T-SQL,
  because loading it takes seconds for each task.
- Pass values as parameters. Where T-SQL takes none, quote with `ConvertTo-SqlName` or `ConvertTo-SqlString`.
- PowerShell has no unit tests here. The integration tests below cover the modules and the roles.

## Integration tests

They need Docker and KVM. The server is a virtual machine with the evaluation edition of Windows Server 2025. The tests
install two instances of the Developer edition of SQL Server 2022 on it. The first run takes about 40 minutes.

```bash
ansible-galaxy collection install --collections-path ../../.. ansible.windows lowlydba.sqlserver
python tests/integration/server/start.py
ansible-test windows-integration --venv --python 3.14
docker compose --file tests/integration/server/compose.yml down --volumes
```

A target can be run alone by its name. CI runs all of them in the `SQL Server` workflow when this collection changes.
The availability group in the tests has no cluster. Failover cluster instances are not tested.
