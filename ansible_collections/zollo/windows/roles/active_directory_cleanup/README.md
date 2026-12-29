# zollo.windows.active_directory_cleanup

Remove what a retired server leaves in Active Directory: its computer account and its DNS records.

## Requirements

- A host with the `ActiveDirectory` and `DnsServer` PowerShell modules, such as a domain controller. The
  retired server itself is not contacted, so set `gather_facts: false`.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `active_directory_cleanup_computer` | | Name of the computer. The default is `inventory_hostname_short` |
| `active_directory_cleanup_host` | required | Inventory name of the host that makes the changes |
| `active_directory_cleanup_dns_zone` | | Zone of the DNS records. Without it, the role leaves DNS alone |
| `active_directory_cleanup_dns_server` | | DNS server to change. The default is the host itself |
| `active_directory_cleanup_dns_types` | `[A, AAAA]` | Types of the DNS records to remove |

`ansible-doc --type role zollo.windows.active_directory_cleanup` shows every key with its values.

## Example

```yaml
- name: Clean up after retired servers
  hosts: retired
  gather_facts: false
  roles:
    - role: zollo.windows.active_directory_cleanup
      vars:
        active_directory_cleanup_host: dc01.example.com
        active_directory_cleanup_dns_zone: example.com
```

## Good to know

- The default removes the account of every host in the play. Check your inventory pattern, and run it with
  `--check` first.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. There is
no way back, except to restore the account from the Active Directory recycle bin.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
