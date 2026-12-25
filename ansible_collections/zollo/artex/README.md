# zollo.artex

Ansible collection for [ARTEX](https://github.com/BaaRai/artex), the self-hosted penetration
testing platform. It uses the [artex-client](https://github.com/zollo/artex-python) Python SDK and
works with official ARTEX and ARTEX070.

ARTEX runs offensive tooling. Only point it at systems you are authorized to test.

## Included content

The collection has the shared authentication code. It has no modules or roles yet.

## Requirements

- ansible-core 2.20 or later
- On the host where the modules run: Python 3.12 or later, and the SDK from `requirements.txt`

## Installation

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/artex"
pip install -r ~/.ansible/collections/ansible_collections/zollo/artex/requirements.txt
```

Do not run `pip install artex-client`. That name on PyPI belongs to an unrelated project.
`ansible-builder` reads `requirements.txt` by itself when it builds an execution environment.

## Authentication

Every module takes the same connection options. Those with an environment variable fall back to it.

| Option | Environment variable | Default |
| --- | --- | --- |
| `url` (required) | `ARTEX_URL` | |
| `token` | `ARTEX_TOKEN` | |
| `username` | | `ARTEX` |
| `password` | `ARTEX_PASSWORD` | |
| `flavor` | `ARTEX_FLAVOR` | Ask the server |
| `validate_certs` | | `true` |
| `ca_path` | | System store |
| `timeout` | | `30` |

Set `token` or `password`. With `password`, each task logs in and logs out again, so prefer a
token in playbooks with many tasks. Keep both in Ansible Vault or another secret store.

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The SDK has its own license, AGPL-3.0-only.

Author: Joe Zollo ([@zollo](https://github.com/zollo))
