# zollo.windows

Content for Windows hosts. It wraps no SDK, so the parts about SDKs and authentication in the `CLAUDE.md` at
the repository root do not apply here. The other conventions and commands do.

- Check `ansible.windows`, `microsoft.ad` and `microsoft.iis` before you add a module, and do not repeat what they have.
- A module is a `.ps1` file with the code and a `.yml` file with the documentation. It has to run in Windows
  PowerShell 5.1. Module names have no `win_` prefix, because the collection name says it already.
- Code that modules share goes in `plugins/module_utils/`, such as `_Dhcp.psm1`.
- PowerShell has no unit tests here. The integration tests below cover the modules and the role.
- `ansible-test sanity` parses the documentation as Python too, so a number before a word, such as
  `127.in-addr`, makes it fail with a syntax warning.
- `windows_admin_center` installs and removes with `async`, because the installer restarts WinRM. That kills
  the installer when WinRM started it, and the host is unreachable afterwards.

- `microsoft.ad` 1.13.0, not released yet, has its own `group_policy_object`, and renames `gpo` to `gpo_link`. The module
  here uses the same options. Once 1.13.0 is out, remove it and let the `group_policy` role use the ones of `microsoft.ad`.

## Integration tests

They need Docker and KVM. The server is a virtual machine with the evaluation edition of Windows Server 2025.
The first start downloads and installs it, which takes about 15 minutes.

```bash
ansible-galaxy collection install --collections-path ../../.. ansible.windows microsoft.ad
python tests/integration/server/start.py
ansible-test windows-integration --venv --python 3.14
docker compose --file tests/integration/server/compose.yml down --volumes
```

The `domain_controller_info` target turns the server into a domain controller for good. The targets run in the order of
their names. `admin_center` and `cluster` need a server that is not a domain controller, so their names sort before it.
Start a new server to run those again. `domain_objects`, `fsx_share` and `group_policy_role` need the domain, so their
names sort after it. A target can be run alone by its name.

- Do not give a target the name of a role. `ansible-test` would run the role instead of the target, and pass.
- `fsx_share` tests against a PowerShell endpoint on the server that stands in for Amazon FSx.
- `cluster` uses one node, with shared disks from an iSCSI target on the server itself.
- `wsus_catalog` downloads the product list of Microsoft Update, which takes up to an hour or more. It only runs with
  `--allow-unstable`, and CI leaves it out. Run it when you change `catalog.ps1` of the `wsus` role.

Windows sometimes hangs during a restart when the host is a virtual machine, as on WSL and in GitHub Actions. Keep
`python tests/integration/server/watch.py` running next to the tests, as CI does. It resets the server then.

CI runs them in the `Windows` workflow when this collection changes.
