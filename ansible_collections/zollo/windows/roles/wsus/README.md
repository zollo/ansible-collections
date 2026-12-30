# zollo.windows.wsus

Install Windows Server Update Services (WSUS) with the Windows Internal Database, as a server that
synchronizes with Microsoft or with another WSUS server.

## Requirements

- Windows Server 2016 or later, with at least 8 GB of memory and 40 GB for the content.
- Access to Microsoft Update or to the upstream server.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `wsus_content_path` | `C:\WSUS` | Folder of the updates |
| `wsus_upstream_server` | | WSUS server to synchronize with. The default is Microsoft Update |
| `wsus_upstream_port` | `8530` | Port of the upstream server |
| `wsus_upstream_tls` | `false` | Whether the upstream server uses HTTPS |
| `wsus_replica` | `false` | Whether to take the approvals, groups and products from the upstream server |
| `wsus_languages` | `[en]` | Languages of the updates |
| `wsus_client_side_targeting` | `true` | Whether Group Policy assigns the computers to groups |
| `wsus_sync_automatically` | `true` | Whether to synchronize on a schedule |
| `wsus_sync_time` | `02:00:00` | Time of the first synchronization of the day, in UTC |
| `wsus_syncs_per_day` | `2` | Synchronizations per day |
| `wsus_computer_groups` | `[]` | Computer groups to create |
| `wsus_classifications` | see `defaults/main.yml` | Classifications to synchronize. This is the complete list |
| `wsus_products` | see `defaults/main.yml` | Products to synchronize, with the titles that WSUS shows. This is the complete list |
| `wsus_approval_rules` | `[]` | Automatic approval rules. Keys: `name`, `classifications`, `products`, `groups`, `enabled`, `state` |
| `wsus_catalog_timeout` | `7200` | How long to wait for the list of products, in seconds |
| `wsus_email` | | Mail server for notifications. Keys: `smtp_host`, `smtp_port`, `smtp_username`, `sender_name`, `sender_address` |
| `wsus_app_pool_queue_length` | `2000` | Requests that IIS queues for WSUS |
| `wsus_app_pool_private_memory` | `0` | Memory limit of the application pool in KB. `0` is no limit |

`ansible-doc --type role zollo.windows.wsus` shows every key with its values.

## Example

```yaml
- name: Set up the update server
  hosts: wsus01
  gather_facts: false
  roles:
    - role: zollo.windows.wsus
      vars:
        wsus_content_path: D:\WSUS
        wsus_computer_groups: [Servers]
        wsus_products: [Windows Server 2019]
        wsus_approval_rules:
          - name: Security updates for servers
            classifications: [Critical Updates, Security Updates]
            groups: [Servers]

- name: Set up the update server of a branch office
  hosts: wsus02
  gather_facts: false
  roles:
    - role: zollo.windows.wsus
      vars:
        wsus_upstream_server: wsus01.example.com
        wsus_replica: true
```

## Good to know

- Microsoft no longer develops WSUS, but supports it in Windows Server 2025.
- The first run downloads the list of products, which can take more than an hour. The role fails when a
  product or a classification is not in it.
- WSUS has the same title for some products and for their group. The role then selects both.
- The list of products and the approval rules are skipped in check mode and for a replica.
- The role does not start the first synchronization of the updates. The schedule does.
- `WsusUtil.exe postinstall` creates the database. The role runs it when the content folder has no
  `WsusContent` folder.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, remove the feature `UpdateServices` with `ansible.windows.win_feature`. That keeps the content and the
database.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
