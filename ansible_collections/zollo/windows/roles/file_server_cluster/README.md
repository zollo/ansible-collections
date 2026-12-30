# zollo.windows.file_server_cluster

Add a file server for general use to a failover cluster, and share folders on its disk.

## Requirements

- A failover cluster with an available disk, such as from the role
  [`failover_cluster`](../failover_cluster/README.md).
- The computer account of the cluster can create computer accounts in its organizational unit.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `file_server_cluster_name` | required | Name of the file server |
| `file_server_cluster_disk` | required | Name of the cluster disk |
| `file_server_cluster_addresses` | `[]` | Static addresses of the file server. The default is DHCP |
| `file_server_cluster_username` | required | Administrator of the cluster |
| `file_server_cluster_password` | required | Password of the account |
| `file_server_cluster_shares` | `[]` | Shares on the disk. Keys: `name`, `path`, `description`, `full`, `change`, `read` |

`ansible-doc --type role zollo.windows.file_server_cluster` shows every key with its values.

## Example

```yaml
- name: Add a file server
  hosts: node01,node02
  gather_facts: false
  roles:
    - role: zollo.windows.file_server_cluster
      vars:
        file_server_cluster_name: files01
        file_server_cluster_disk: Data
        file_server_cluster_addresses: [192.0.2.21]
        file_server_cluster_username: EXAMPLE\cluster-admin
        file_server_cluster_password: "{{ vault_cluster_password }}"
        file_server_cluster_shares:
          - name: Data
            path: E:\Data
            change: [EXAMPLE\Staff]
```

## Good to know

- The lists of accounts are complete. The role removes other accounts from the share.
- It does not remove shares that you take out of the list, and does not set the permissions of the folders.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run `Remove-ClusterGroup -RemoveResources` on a node. The files stay on the disk.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
