# zollo.windows.defender

Install Microsoft Defender Antivirus, set its exclusions and real-time protection, and update it. Or remove
it.

## Requirements

- Windows Server 2016 or later. Other Windows versions do not have it as a feature that can be removed.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `defender_state` | `present` | `present` or `absent` |
| `defender_update` | `true` | Whether to update the security intelligence |
| `defender_real_time_protection` | | Whether real-time protection is on. The default keeps the current setting |
| `defender_exclusions` | `[]` | Exclusions. See `zollo.windows.defender_exclusion` for the options. Keys: `type`, `values`, `state` |

`ansible-doc --type role zollo.windows.defender` shows every key with its values.

## Example

```yaml
- name: Protect the database servers
  hosts: databases
  gather_facts: false
  roles:
    - role: zollo.windows.defender
      vars:
        defender_real_time_protection: true
        defender_exclusions:
          - values: ['D:\Data', 'E:\Logs']
            state: pure
```

## Good to know

- The role restarts the server when it installs or removes the feature.
- Group Policy and tamper protection win over the role. It fails when Defender ignores a change.
- With `defender_update`, a run reports a change whenever Microsoft has published an update.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back an installation, run the role with `defender_state: absent`.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
