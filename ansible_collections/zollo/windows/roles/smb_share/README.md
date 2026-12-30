# zollo.windows.smb_share

Create a folder, set its permissions and share it over SMB, or stop sharing it.

## Requirements

- Windows Server 2016 or later, or Windows 10 or later.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `smb_share_state` | `present` | `present` or `absent` |
| `smb_share_name` | required | Name of the share |
| `smb_share_path` | required | Folder on the server |
| `smb_share_description` | | Description of the share |
| `smb_share_full` | `[]` | Accounts with full access to the share |
| `smb_share_change` | `[]` | Accounts with read and write access to the share |
| `smb_share_read` | `[]` | Accounts with read access to the share |
| `smb_share_deny` | `[]` | Accounts without access to the share |
| `smb_share_list` | `false` | Whether users also see the files and folders that they cannot open |
| `smb_share_caching_mode` | `Manual` | Which files clients can keep offline |
| `smb_share_encrypt` | `false` | Whether the share requires SMB encryption |
| `smb_share_folder_permissions` | `[]` | Permissions to add to the folder or to remove from it. Keys: `account`, `rights`, `type`, `inherit`, `propagation`, `state` |
| `smb_share_remove_folder` | `false` | Whether `absent` also removes the folder with everything in it |

`ansible-doc --type role zollo.windows.smb_share` shows every key with its values.

## Example

```yaml
- name: Share the data of the staff
  hosts: files01
  gather_facts: false
  roles:
    - role: zollo.windows.smb_share
      vars:
        smb_share_name: data
        smb_share_path: D:\Data
        smb_share_change: [EXAMPLE\Staff]
        smb_share_encrypt: true
        smb_share_folder_permissions:
          - account: EXAMPLE\Staff
            rights: Modify
```

## Good to know

- The lists of accounts are complete. The role removes other accounts from the share, but not from the folder.
- Include the role in a loop for more than one share.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run the role with `smb_share_state: absent`. That does not restore the permissions of the folder.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
