# zollo.windows

Ansible collection for Windows Server. It adds to `ansible.windows` and `microsoft.ad`, and does not repeat
what they can do.

## Included content

| Module | Purpose |
| --- | --- |
| `zollo.windows.dhcp_scope` | Create, change and remove DHCP scopes |
| `zollo.windows.dhcp_scope_info` | Get DHCP scopes |
| `zollo.windows.dhcp_lease_info` | Get DHCP leases and reservations |
| `zollo.windows.dns_zone_info` | Get DNS zones |
| `zollo.windows.domain_controller_info` | Get the domain controllers of a domain |
| `zollo.windows.msi_info` | Get the properties of an MSI package |

| Role | Purpose |
| --- | --- |
| [`zollo.windows.windows_admin_center`](roles/windows_admin_center/README.md) | Install, configure and remove Windows Admin Center |

Run `ansible-doc zollo.windows.dhcp_scope` for the options and examples of a module.

These modules in other collections do the related work:

| Task | Module |
| --- | --- |
| Manage DHCP leases and reservations | `ansible.windows.win_dhcp_lease` |
| Manage DNS zones and records | `ansible.windows.win_dns_zone`, `ansible.windows.win_dns_record` |
| Get DNS records | `ansible.windows.win_dns_record_info` |
| Manage organizational units | `microsoft.ad.ou` |
| Get Group Policy Objects | `microsoft.ad.group_policy_object_info` |

## Requirements

- ansible-core 2.20 or later
- The `ansible.windows` and `microsoft.ad` collections, which `ansible-galaxy` installs too
- On the Windows host: Windows PowerShell 5.1, and the PowerShell module of the server role, such as
  `DhcpServer`. The documentation of each module names it.

The modules work on the DHCP or DNS server itself. With `computer_name`, they can also run on another host
that has the management tools.

## Installation

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/windows"
```

## Example

```yaml
- name: Set up the network of an office
  hosts: dhcp_servers
  gather_facts: false
  tasks:
    - name: Create the scope
      zollo.windows.dhcp_scope:
        scope_id: 192.0.2.0
        name: Office
        subnet_mask: 255.255.255.0
        start_range: 192.0.2.50
        end_range: 192.0.2.200
        router: [192.0.2.1]
        dns_servers: [192.0.2.10]

    - name: Reserve an address for the printer
      ansible.windows.win_dhcp_lease:
        scope_id: 192.0.2.0
        ip: 192.0.2.100
        mac: 00-00-5E-00-53-01
        reservation_name: printer
```

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

Author: Joe Zollo ([@zollo](https://github.com/zollo))
