# zollo.windows.dns_server

Install the DNS server role of Windows, and manage its zones and records.

## Requirements

- Windows Server 2016 or later.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `dns_server_zone_type` | `primary` | Type of a zone that does not set its own |
| `dns_server_zone_replication` | `none` | Replication of a zone that does not set its own. `none` keeps it in a file |
| `dns_server_zones` | `[]` | Zones. Keys: `name`, `type`, `replication`, `dynamic_update`, `dns_servers`, `forwarder_timeout`, `state` |
| `dns_server_record_ttl` | `3600` | Time to live of a record that does not set its own, in seconds |
| `dns_server_records` | `[]` | Records. Keys: `zone`, `name`, `type`, `value`, `ttl`, `port`, `priority`, `weight`, `state` |

`ansible-doc --type role zollo.windows.dns_server` shows every key with its values.

## Example

```yaml
- name: Set up the DNS server
  hosts: dns01
  gather_facts: false
  roles:
    - role: zollo.windows.dns_server
      vars:
        dns_server_zones:
          - name: example.com
        dns_server_records:
          - zone: example.com
            name: www
            value: [192.0.2.80]
```

## Good to know

- The role fails when a record is in a zone that does not exist.
- It does not remove zones and records that you take out of the lists. Set `state: absent` on them.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run the role again with `state: absent` on the zones.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
