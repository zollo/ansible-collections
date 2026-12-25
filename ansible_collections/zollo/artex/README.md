# zollo.artex

Ansible collection for [ARTEX](https://github.com/BaaRai/artex), the self-hosted penetration
testing platform. It uses the [artex-client](https://github.com/zollo/artex-python) Python SDK and
works with official ARTEX and ARTEX070.

ARTEX runs offensive tooling. Only point it at systems you are authorized to test.

## Included content

| Module | Purpose |
| --- | --- |
| `zollo.artex.company` | Create and delete companies and manage their scope rules |
| `zollo.artex.company_info` | Get companies |
| `zollo.artex.task` | Create, change, pause, resume and delete penetration test tasks |
| `zollo.artex.task_info` | Get tasks and their status |
| `zollo.artex.finding` | Review or delete a finding |
| `zollo.artex.finding_info` | Get findings |
| `zollo.artex.asset_intercept_rule` | Keep every task away from an asset |
| `zollo.artex.intercept_rule` | Allow, deny or ask before an agent runs a command |
| `zollo.artex.llm_profile` | Manage the LLM endpoints that agents use |
| `zollo.artex.mcp_server` | Manage the MCP servers that agents use |
| `zollo.artex.notify_channel` | Manage where ARTEX sends findings |
| `zollo.artex.task_category` | Manage task categories |
| `zollo.artex.task_template` | Manage task templates |
| `zollo.artex.settings` | Read and change the settings of the server |

Run `ansible-doc zollo.artex.task` for the options and examples of a module. The collection has no
roles yet.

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

Set the connection once for a whole play with the `artex` action group:

```yaml
- name: Test the Acme shop
  hosts: localhost
  gather_facts: false
  module_defaults:
    group/zollo.artex.artex:
      url: https://artex.example.com
      token: "{{ artex_token }}"
  tasks:
    - name: Create the company
      zollo.artex.company:
        name: Acme
        scope:
          - value: acme.example
      register: acme

    - name: Start the penetration test
      zollo.artex.task:
        name: Acme shop
        goal: >-
          Assess https://shop.acme.example for authentication bypass. Success is a reproducible
          request that reaches an authenticated page without valid credentials.
        company_ids: ["{{ acme.company.id }}"]
```

ARTEX never returns a stored secret, such as an API key. The modules send one when ARTEX has none
yet, and otherwise only with `update_secrets: true`.

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The SDK has its own license, AGPL-3.0-only.

Author: Joe Zollo ([@zollo](https://github.com/zollo))
