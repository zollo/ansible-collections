# zollo.windows.windows_admin_center

Install, configure and remove [Windows Admin Center](https://learn.microsoft.com/windows-server/manage/windows-admin-center/overview)
as a gateway in administration mode.

## Requirements

- Windows Server 2016 or later, or Windows 11. Microsoft does not support Windows Admin Center on a domain
  controller.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.
- For constrained delegation, a host with the `ActiveDirectory` PowerShell module and an account that can
  change the computer objects.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `windows_admin_center_state` | `present` | `present` or `absent` |
| `windows_admin_center_installer` | `https://aka.ms/WACDownload` | URL of the installer, or its path on the Windows host |
| `windows_admin_center_port` | `8443` | HTTPS port of the website |
| `windows_admin_center_certificate_thumbprint` | | Certificate for the website, from `Cert:\LocalMachine\My` |
| `windows_admin_center_delegation_targets` | `[]` | Computers that trust the gateway for constrained delegation |
| `windows_admin_center_gateway_name` | `inventory_hostname_short` | Name of the gateway in Active Directory |
| `windows_admin_center_delegation_host` | | Inventory name of the host that changes Active Directory |

## Example

```yaml
- name: Install Windows Admin Center
  hosts: gateways
  gather_facts: false
  roles:
    - role: zollo.windows.windows_admin_center
      vars:
        windows_admin_center_port: 443
        windows_admin_center_certificate_thumbprint: 0123456789ABCDEF0123456789ABCDEF01234567
        windows_admin_center_delegation_targets: [server01, server02]
        windows_admin_center_delegation_host: dc01.example.com
```

## Good to know

- Set a certificate. Without one, the installer creates a self-signed certificate that expires after 60 days.
- Windows Admin Center looks its certificate up by name, and takes the one that expires last. The role fails when
  that is another one than you set, or when Windows does not trust yours.
- The role gives the service account, `NETWORK SERVICE`, read access to the private key of the certificate.
- The installer restarts WinRM and sets the WinRM `TrustedHosts` of the gateway to `*`. The role leaves that as
  it is.
- The role does not upgrade. Windows Admin Center updates itself unless you turn that off in its settings.
- Versions up to 2110 were MSI packages with another product ID. The role does not find or remove them.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back, run it with `windows_admin_center_state: absent`, which also removes the delegation for the listed
computers. It does not restore `TrustedHosts` or the permissions of the private key.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
