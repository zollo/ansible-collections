# ansible-collections

Joe Zollo's Ansible collections, one directory each under `ansible_collections/zollo/`.

| Collection | Automates | Python SDK |
| --- | --- | --- |
| [`zollo.artex`](ansible_collections/zollo/artex/) | ARTEX penetration testing servers | [artex-python](https://github.com/zollo/artex-python) |
| [`zollo.digicert`](ansible_collections/zollo/digicert/) | DigiCert CertCentral, Private CA and Trust Lifecycle Manager | [digicert-python](https://github.com/zollo/digicert-python) |

`zollo.artex` has its first modules. `zollo.digicert` only has the shared authentication code so far.

## Install

The collections are not on Ansible Galaxy yet. Install one from this repository, then its SDK:

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/artex"
pip install -r ~/.ansible/collections/ansible_collections/zollo/artex/requirements.txt
```

They need ansible-core 2.20 or later, and Python 3.12 or later where the modules run.

## Develop

See [CLAUDE.md](CLAUDE.md) for the conventions, the commands and how to add a collection.

## License

GPL-3.0-or-later. Each collection has its own `LICENSE` file.
