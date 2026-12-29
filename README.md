# ansible-collections

Joe Zollo's Ansible collections, one directory each under `ansible_collections/zollo/`.

| Collection | Automates | Python SDK |
| --- | --- | --- |
| [`zollo.artex`](ansible_collections/zollo/artex/) | ARTEX penetration testing servers | [artex-python](https://github.com/zollo/artex-python) |
| [`zollo.digicert`](ansible_collections/zollo/digicert/) | DigiCert CertCentral, Private CA and Trust Lifecycle Manager | [digicert-python](https://github.com/zollo/digicert-python) |
| [`zollo.mssql`](ansible_collections/zollo/mssql/) | Microsoft SQL Server on Windows | |
| [`zollo.windows`](ansible_collections/zollo/windows/) | DHCP and DNS servers, domain controllers and Windows Admin Center on Windows | |

The [documentation site](https://zollo.github.io/ansible-collections/) covers every module and role.

## Install

The collections are not on Ansible Galaxy yet. Install one from this repository, then its SDK if the table has one:

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/artex"
pip install -r ~/.ansible/collections/ansible_collections/zollo/artex/requirements.txt
```

They need ansible-core 2.20 or later. The modules that use an SDK need Python 3.12 or later where they run.

## Develop

See [CLAUDE.md](CLAUDE.md) for the conventions, the commands and how to add a collection.

## License

GPL-3.0-or-later. Each collection has its own `LICENSE` file.
