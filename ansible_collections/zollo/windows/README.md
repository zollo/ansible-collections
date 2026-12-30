# zollo.windows

Ansible collection for Windows Server. It adds to `ansible.windows` and `microsoft.ad`, and does not repeat
what they can do.

## Included content

| Module | Purpose |
| --- | --- |
| `zollo.windows.ad_access_rule` | Manage access rules of an Active Directory object |
| `zollo.windows.defender_exclusion` | Manage exclusions of Microsoft Defender Antivirus |
| `zollo.windows.defender_update` | Update Microsoft Defender Antivirus |
| `zollo.windows.dhcp_scope` | Create, change and remove DHCP scopes |
| `zollo.windows.dhcp_scope_info` | Get DHCP scopes |
| `zollo.windows.dhcp_lease_info` | Get DHCP leases and reservations |
| `zollo.windows.dns_zone_info` | Get DNS zones |
| `zollo.windows.domain_controller_info` | Get the domain controllers of a domain |
| `zollo.windows.fsx_share` | Manage file shares of Amazon FSx for Windows File Server |
| `zollo.windows.group_policy_inheritance` | Block or allow the inheritance of Group Policy |
| `zollo.windows.group_policy_object` | Manage Group Policy Objects and their registry values |
| `zollo.windows.iis_mime_type` | Manage MIME types of IIS |
| `zollo.windows.iis_mime_type_info` | Get MIME types of IIS |
| `zollo.windows.msi_info` | Get the properties of an MSI package |
| `zollo.windows.self_signed_certificate` | Manage self-signed certificates |

| Role | Purpose |
| --- | --- |
| [`zollo.windows.active_directory`](roles/active_directory/README.md) | Create a domain, and add and remove domain controllers |
| [`zollo.windows.active_directory_cleanup`](roles/active_directory_cleanup/README.md) | Remove the computer account and DNS records of a retired server |
| [`zollo.windows.active_directory_site`](roles/active_directory_site/README.md) | Set up a site with its site link, subnets and reverse lookup zones |
| [`zollo.windows.defender`](roles/defender/README.md) | Install, configure and update Microsoft Defender Antivirus |
| [`zollo.windows.dns_server`](roles/dns_server/README.md) | Install a DNS server and manage its zones and records |
| [`zollo.windows.docker`](roles/docker/README.md) | Install, configure and remove Docker Engine |
| [`zollo.windows.failover_cluster`](roles/failover_cluster/README.md) | Create a failover cluster and add its nodes |
| [`zollo.windows.file_server_cluster`](roles/file_server_cluster/README.md) | Add a clustered file server to a failover cluster |
| [`zollo.windows.group_policy`](roles/group_policy/README.md) | Manage Group Policy Objects with their links and inheritance |
| [`zollo.windows.smb_share`](roles/smb_share/README.md) | Share a folder over SMB, with its permissions |
| [`zollo.windows.windows_admin_center`](roles/windows_admin_center/README.md) | Install, configure and remove Windows Admin Center |
| [`zollo.windows.wsus`](roles/wsus/README.md) | Install and configure Windows Server Update Services |

Run `ansible-doc zollo.windows.dhcp_scope` for the options and examples of a module.

These modules in other collections do the related work:

| Task | Module |
| --- | --- |
| Manage DHCP leases and reservations | `ansible.windows.win_dhcp_lease` |
| Manage DNS zones and records | `ansible.windows.win_dns_zone`, `ansible.windows.win_dns_record` |
| Get DNS records | `ansible.windows.win_dns_record_info` |
| Manage organizational units and computers | `microsoft.ad.ou`, `microsoft.ad.computer` |
| Manage group managed service accounts and the KDS root key | `microsoft.ad.service_account`, `microsoft.ad.kds_root_key` |
| Link Group Policy Objects | `microsoft.ad.gpo` |
| Manage websites and application pools | `microsoft.iis.website`, `microsoft.iis.web_app_pool` |
| Get disks, and whether a restart is pending | `ansible.windows.win_disk_info`, `ansible.windows.win_reboot_info` |

## Requirements

- ansible-core 2.20 or later
- The `ansible.windows` and `microsoft.ad` collections, which `ansible-galaxy` installs too
- On the Windows host: Windows PowerShell 5.1, and the PowerShell module of the server role, such as
  `DhcpServer`. The documentation of each module names it.

The DHCP and DNS modules work on the server itself. With `computer_name`, they can also run on another host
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
