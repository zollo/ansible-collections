# zollo.windows.active_directory_site

Prepare Active Directory for a new location: a site, a site link to an existing site, the subnets and their
reverse lookup zones.

## Requirements

- Run it on a domain controller with the DNS server, as a member of Enterprise Admins.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `active_directory_site_name` | required | Name of the site |
| `active_directory_site_description` | | Description of the site |
| `active_directory_site_link_to` | | Existing site to connect the site to |
| `active_directory_site_link_name` | | Name of the site link. The default joins both names with a dash |
| `active_directory_site_link_cost` | `100` | Cost of the site link |
| `active_directory_site_link_interval` | `15` | Replication interval of the site link, in minutes |
| `active_directory_site_link_notification` | `true` | Whether changes replicate at once, without waiting for the interval |
| `active_directory_site_subnets` | `[]` | Subnets of the site. Keys: `name`, `description`, `location`, `reverse_zone` |
| `active_directory_site_reverse_zones` | `true` | Whether to create reverse lookup zones for the IPv4 subnets |
| `active_directory_site_reverse_zone_replication` | `forest` | Where Active Directory replicates the reverse zones |

`ansible-doc --type role zollo.windows.active_directory_site` shows every key with its values.

## Example

```yaml
- name: Prepare Active Directory for London
  hosts: dc01
  gather_facts: false
  roles:
    - role: zollo.windows.active_directory_site
      vars:
        active_directory_site_name: London
        active_directory_site_link_to: Default-First-Site-Name
        active_directory_site_subnets:
          - name: 192.0.2.0/24
            description: Servers
```

## Good to know

- A reverse zone covers whole octets, so a `/22` subnet gets the zone of its `/16`.
- The role adds and changes. It does not remove subnets that you take out of the list.
- Use `microsoft.ad.ou` for organizational units, `microsoft.ad.kds_root_key` for the KDS root key and
  [`group_policy`](../group_policy/README.md) for policies.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, remove the objects with `state: absent` in `microsoft.ad.site_link`, `microsoft.ad.site_subnet`,
`microsoft.ad.site` and `ansible.windows.win_dns_zone`.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
