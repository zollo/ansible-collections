# zollo.windows.active_directory

Create an Active Directory domain, add domain controllers to it, or demote them.

## Requirements

- Windows Server 2016 or later, with a static address and with its final name.
- For another domain controller, a DNS client that finds the domain.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `active_directory_state` | `domain_controller` | `domain` creates a new forest with one domain. `domain_controller` adds the server to a domain. `member_server` demotes it |
| `active_directory_domain_name` | | DNS name of the domain. Required, except to demote |
| `active_directory_safe_mode_password` | | Password for Directory Services Restore Mode. Required, except to demote |
| `active_directory_admin_username` | | Domain administrator. Required, except to create a domain |
| `active_directory_admin_password` | | Password of the domain administrator |
| `active_directory_local_admin_password` | | New password of the local administrator. Required to demote |
| `active_directory_netbios_name` | | Short name of a new domain |
| `active_directory_site` | | Site of the domain controller |
| `active_directory_database_path` | | Folder of the database |
| `active_directory_log_path` | | Folder of the logs |
| `active_directory_sysvol_path` | | Folder of SYSVOL |
| `active_directory_install_dns` | | Whether to install the DNS server |
| `active_directory_dns_delegation` | | Whether to create a delegation for a new domain in the parent zone |
| `active_directory_domain_mode` | | Functional level of a new domain |
| `active_directory_forest_mode` | | Functional level of a new forest |
| `active_directory_media_path` | | Folder with installation media, to copy less over the network |
| `active_directory_reboot_timeout` | `1200` | How long a restart can take, in seconds |

`ansible-doc --type role zollo.windows.active_directory` shows every key with its values.

## Example

```yaml
- name: Create the domain
  hosts: dc01
  gather_facts: false
  roles:
    - role: zollo.windows.active_directory
      vars:
        active_directory_state: domain
        active_directory_domain_name: example.com
        active_directory_safe_mode_password: "{{ vault_safe_mode_password }}"

- name: Add domain controllers, one after the other
  hosts: dc02,dc03
  serial: 1
  gather_facts: false
  roles:
    - role: zollo.windows.active_directory
      vars:
        active_directory_domain_name: example.com
        active_directory_admin_username: administrator@example.com
        active_directory_admin_password: "{{ vault_admin_password }}"
        active_directory_safe_mode_password: "{{ vault_safe_mode_password }}"
```

## Good to know

- The role restarts the server, and then waits until Active Directory answers.
- It cannot demote the last domain controller of a domain.
- It only creates and demotes. It does not change the paths, the site or the levels of a domain controller
  that exists.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back an added domain controller, run the role with `active_directory_state: member_server`. A new domain
cannot be rolled back.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
