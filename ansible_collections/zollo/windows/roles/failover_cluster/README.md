# zollo.windows.failover_cluster

Install Failover Clustering on the hosts of a play, create a cluster from them, and set its disks, networks
and quorum.

## Requirements

- Windows Server 2016 or later. Microsoft does not support domain controllers as nodes.
- An account that is an administrator of every node, and that can create the computer account of the cluster.
- Shared disks have to be online, partitioned and formatted. See `ansible.windows.win_initialize_disk`,
  `win_partition` and `win_format`.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `failover_cluster_name` | required | Name of the cluster |
| `failover_cluster_nodes` | | Names of the nodes. The default is `inventory_hostname_short` of every host in the play |
| `failover_cluster_addresses` | `[]` | Static addresses of the cluster. The default is DHCP |
| `failover_cluster_ignored_networks` | `[]` | Networks that the cluster gets no address in, such as `192.0.2.0/24` |
| `failover_cluster_access_point` | `ActiveDirectoryAndDns` | Where the cluster gets its name. `Dns` works without a computer account |
| `failover_cluster_username` | required | Account that creates the cluster |
| `failover_cluster_password` | required | Password of the account |
| `failover_cluster_validate` | `true` | Whether to run the validation tests of Microsoft before the cluster gets new nodes |
| `failover_cluster_disks` | `[]` | Disks to add to the cluster. Keys: `unique_id`, `name` |
| `failover_cluster_networks` | `[]` | Networks to configure. Keys: `address`, `name`, `role`, `metric` |
| `failover_cluster_quorum` | | Witness of the cluster. The default keeps the one that Windows chose. Keys: `type`, `resource` |

`ansible-doc --type role zollo.windows.failover_cluster` shows every key with its values.

## Example

```yaml
- name: Create a cluster
  hosts: node01,node02
  gather_facts: false
  roles:
    - role: zollo.windows.failover_cluster
      vars:
        failover_cluster_name: cluster01
        failover_cluster_addresses: [192.0.2.20]
        failover_cluster_username: EXAMPLE\cluster-admin
        failover_cluster_password: "{{ vault_cluster_password }}"
        failover_cluster_quorum:
          type: file_share
          resource: \\files01\witness
```

## Good to know

- The role adds nodes and disks. It does not remove them.
- Validation warnings do not stop the role, but failures do. Its report is in `C:\Windows\Cluster\Reports` on
  the first host.
- The role does not create the shared disks. Do that with the modules of your hypervisor or storage.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run `Remove-Cluster -CleanupAD` on a node.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
