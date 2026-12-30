# zollo.windows.group_policy

Manage Group Policy Objects, their registry values and links, and the inheritance of organizational units.

## Requirements

- Run it on a domain controller, or on a member server as a domain administrator with a connection that can
  pass on its credentials.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `group_policy_objects` | `[]` | Group Policy Objects. See `zollo.windows.group_policy_object` for their options. Keys: `name`, `description`, `status`, `registry_values`, `links`, `state` |
| `group_policy_inheritance` | `[]` | Organizational units or domains, and whether they block the policies from above. Keys: `target`, `blocked` |

`ansible-doc --type role zollo.windows.group_policy` shows every key with its values.

## Example

```yaml
- name: Send the servers to WSUS
  hosts: dc01
  gather_facts: false
  roles:
    - role: zollo.windows.group_policy
      vars:
        group_policy_objects:
          - name: Windows Update
            status: user_disabled
            registry_values:
              - key: HKLM\Software\Policies\Microsoft\Windows\WindowsUpdate
                value_name: WUServer
                type: string
                value: http://wsus.example.com:8530
              - key: HKLM\Software\Policies\Microsoft\Windows\WindowsUpdate\AU
                value_name: UseWUServer
                type: dword
                value: 1
            links:
              - target: OU=Servers,DC=example,DC=com
        group_policy_inheritance:
          - target: OU=Lab,DC=example,DC=com
            blocked: true
```

## Good to know

- The role does not remove policies, values or links that you take out of the lists. Set `state: absent` on
  them.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run the role again with `state: absent` on the policies.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
