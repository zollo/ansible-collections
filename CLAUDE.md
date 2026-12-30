# ansible-collections

This repository holds all of Joe Zollo's Ansible collections, in the `zollo` namespace. Most of them
wrap one of Joe's Python SDKs.

| Collection | SDK |
| --- | --- |
| `zollo.artex` | [artex-python](https://github.com/zollo/artex-python), imported as `artex_client` |
| `zollo.digicert` | [digicert-python](https://github.com/zollo/digicert-python), imported as `digicert` |
| `zollo.windows` | None. It has PowerShell modules and roles for Windows hosts |

## Always

- Review Ansible code with the `ansible-good-practices` and `ansible-zen` skills before you open a
  pull request.
- Create collections with the `ansible-new-collection` skill and roles with `ansible-new-role`.
- Answer Ansible questions with the `ansible-docs` skill, and use it to review code against the
  official Ansible ecosystem documentation.

The skills come from the
[ai-skills-ansible](https://github.com/leogallego/ai-skills-ansible) marketplace, installed for the
user and not through this repository's settings. `ansible-docs` needs its `ansible-know` MCP server,
which needs `uvx` on the `PATH`. If a skill or its server is missing, say so. Do not imitate it.

## Layout

```text
ansible_collections/zollo/<collection>/   one collection, published on its own
  galaxy.yml                              metadata and version
  requirements.txt                        the pinned SDK, also read by ansible-builder
  meta/runtime.yml                        requires_ansible and action_groups
  plugins/doc_fragments/auth.py           documentation of the connection options
  plugins/module_utils/auth.py            argument spec, client and error handling
  plugins/modules/                        the modules
  roles/                                  the roles, each with a README.md
  changelogs/fragments/                   one fragment per change
  tests/unit/                             pytest tests, in the same tree as plugins/
```

`ansible-test` only runs inside an `ansible_collections/<namespace>/<name>` path, so keep it. Lint
settings, pre-commit hooks and workflows live once in the repository root and cover every
collection. The collections share no code, because each is installed without the others.

## Modules

`zollo.windows` has no SDK and no `auth.py`. Its own `CLAUDE.md` says what differs.

- Name a module after one resource, in the singular: `zollo.artex.task`. When an SDK covers several
  products, start with the product: `zollo.digicert.certcentral_order`.
- A module that only reads ends in `_info`. It never reports a change.
- A module that writes takes `state`, compares with what the server has before it changes
  anything, supports check mode and diff mode, and changes nothing on a second run. When the API
  cannot be made idempotent, say so in the module documentation.
- Call the API through the SDK only. If the SDK lacks something, add it to the SDK first.
- Keep the module file small, and put logic that modules share in `plugins/module_utils/`.
- Mark every option that holds a secret with `no_log: True`, and do not return secrets.
- Write unit tests for each module.

### Authentication

Do not define connection options in a module. Take them from `auth.py`:

```python
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)

module = AnsibleModule(
    argument_spec={**auth_argument_spec(), "task_id": {"type": "int"}},
    required_one_of=AUTH_REQUIRED_ONE_OF,
    supports_check_mode=True,
)
with artex_client(module) as client:
    tasks = client.tasks.list()
module.exit_json(changed=False, tasks=tasks)
```

The `with` block fails the module with a clear message when the SDK is missing or the API returns an
error. Catch only the errors that mean something to the module, such as `NotFoundError`.

| Module for | Argument spec and client | `extends_documentation_fragment` | Action group |
| --- | --- | --- | --- |
| ARTEX | `auth_argument_spec`, `artex_client` | `zollo.artex.auth` | `artex` |
| CertCentral | `certcentral_argument_spec`, `certcentral_client` | `zollo.digicert.auth`, `zollo.digicert.auth.certcentral` | `certcentral` |
| Private CA | `private_ca_argument_spec`, `private_ca_client` | `zollo.digicert.auth`, `zollo.digicert.auth.one` | `private_ca` |
| Trust Lifecycle Manager | `trust_lifecycle_argument_spec`, `trust_lifecycle_client` | `zollo.digicert.auth`, `zollo.digicert.auth.one` | `trust_lifecycle` |

Private CA and Trust Lifecycle Manager modules also pass `ONE_REQUIRED_ONE_OF` and
`ONE_REQUIRED_BY`. Add each module to its action group under `action_groups` in `meta/runtime.yml`,
so that a playbook can set the connection once with `module_defaults`:

```yaml
module_defaults:
  group/zollo.artex.artex:
    url: https://artex.example.com
    token: "{{ artex_token }}"
```

### SDK dependency

`requirements.txt` pins the SDK to the wheel of a GitHub release. Do not replace it with a package
name: `artex-client` on PyPI is someone else's project, and `digicert-python` is not on PyPI. The
SDKs need Python 3.12, which is why the collections require ansible-core 2.20.
`tests/unit/requirements.txt` is a link to the same file.

## Commands

Set up once from the repository root:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt && pre-commit install
```

Lint everything with `ANSIBLE_COLLECTIONS_PATH=$PWD pre-commit run --all-files`. `ansible-lint` needs `ansible.windows` and
`microsoft.ad` for the roles of `zollo.windows`, so install them first, as `.github/workflows/ci.yml` does. Run the rest in a collection's directory:

```bash
ansible-test sanity --docker default
ansible-test units --docker default
antsibull-changelog lint
ansible-galaxy collection build --output-path /tmp
```

On WSL, `ansible-test --docker` crashes while it reads the mount table. Use
`--venv --python 3.14` there, or whichever Python is installed. CI runs the Docker variant.

[Retype](https://retype.com) builds the [documentation site](https://zollo.github.io/ansible-collections/)
from the READMEs of the collections and roles, and from the documentation inside the modules, so do
not write pages by hand. CI builds it for every pull request, fails on any warning, and publishes
`main`. To build it into `docs/build`:

```bash
pip install -r docs/requirements.txt
npm install --global retypeapp@4.6.0
docs/build.sh
```

## Changes and releases

- Branches are `feature/...` or `fix/...`. Commits and pull request titles follow
  [Conventional Commits](https://www.conventionalcommits.org), such as `feat(artex): add task module`.
- Add a fragment to `changelogs/fragments/` for each change that users notice. `antsibull-changelog`
  lists new modules by itself.
- Collections have their own semantic versions. To release one, set `version` in `galaxy.yml`, run
  `antsibull-changelog release` in its directory and merge that. Then push the tag
  `<collection>-v<version>`, such as `artex-v1.0.0`, which publishes to Ansible Galaxy. Only push a
  tag when Joe asks for the release.

## Add a collection

1. Run the `ansible-new-collection` skill with the target `ansible_collections/zollo/<name>`.
2. Delete what the repository root already provides (`.github/`, `.pre-commit-config.yaml`,
   `.gitignore`, tox and editor settings) and all sample content.
3. Copy the pattern of an existing collection: the metadata in `galaxy.yml` and `meta/runtime.yml`
   and, when it wraps an SDK, `requirements.txt` with the pinned SDK, `auth.py` twice and
   `tests/config.yml`.
4. Write its `README.md` and `CLAUDE.md`, and add it to the tables here and in `README.md`.

CI finds the new directory by itself.
