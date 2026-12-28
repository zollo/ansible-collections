# zollo.windows

Content for Windows hosts. It wraps no SDK, so the parts about SDKs and authentication in the `CLAUDE.md` at
the repository root do not apply here. The other conventions and commands do.

- Check `ansible.windows` and `microsoft.ad` before you add a module, and do not repeat what they have.
- A module is a `.ps1` file with the code and a `.yml` file with the documentation. It has to run in Windows
  PowerShell 5.1. Module names have no `win_` prefix, because the collection name says it already.
- Code that modules share goes in `plugins/module_utils/`, such as `_Dhcp.psm1`.
- PowerShell has no unit tests here. The integration tests below cover the modules and the role.
- `ansible-test sanity` parses the documentation as Python too, so a number before a word, such as
  `127.in-addr`, makes it fail with a syntax warning.
- `windows_admin_center` installs and removes with `async`, because the installer restarts WinRM. That kills
  the installer when WinRM started it, and the host is unreachable afterwards.

## Integration tests

They need Docker and KVM. The server is a virtual machine with the evaluation edition of Windows Server 2025.
The first start downloads and installs it, which takes about 15 minutes.

```bash
ansible-galaxy collection install --collections-path ../../.. ansible.windows microsoft.ad
python tests/integration/server/start.py
ansible-test windows-integration --venv --python 3.14
docker compose --file tests/integration/server/compose.yml down --volumes
```

The `domain_controller_info` target turns the server into a domain controller for good. The other targets run on it too, except `admin_center`, which runs
first when you run all of them. Start a new server to run that one again. A target can be run alone by its name.

CI runs them in the `Windows` workflow when this collection changes.
