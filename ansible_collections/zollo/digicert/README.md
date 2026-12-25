# zollo.digicert

Ansible collection for DigiCert CertCentral, DigiCert ONE Private CA and Trust Lifecycle Manager.
It uses the [digicert-python](https://github.com/zollo/digicert-python) SDK.

## Included content

| Module | Purpose |
| --- | --- |
| `zollo.digicert.certcentral_order` | Order, reissue, renew, cancel and revoke TLS certificates |
| `zollo.digicert.certcentral_order_info` | Get orders |
| `zollo.digicert.certcentral_certificate` | Download a certificate to a file |
| `zollo.digicert.certcentral_domain` | Add, validate, deactivate and delete domains |
| `zollo.digicert.certcentral_domain_info` | Get domains |
| `zollo.digicert.certcentral_organization_info` | Get organizations |
| `zollo.digicert.private_ca_certificate` | Keep a certificate file from Private CA valid, or revoke a certificate |
| `zollo.digicert.private_ca_authority_info` | Get CAs |
| `zollo.digicert.private_ca_template_info` | Get certificate templates |
| `zollo.digicert.trust_lifecycle_certificate` | Keep a certificate file from Trust Lifecycle Manager valid, or revoke a certificate |
| `zollo.digicert.trust_lifecycle_certificate_info` | Search the certificate inventory |
| `zollo.digicert.trust_lifecycle_profile_info` | Get certificate profiles |

Run `ansible-doc zollo.digicert.certcentral_order` for the options and examples of a module. The
collection has no roles yet.

Placing an order can cost money. Run a playbook with `--check` first to see what it would order.

## Requirements

- ansible-core 2.20 or later
- On the host where the modules run: Python 3.12 or later, and the SDK from `requirements.txt`

## Installation

```bash
ansible-galaxy collection install \
  "git+https://github.com/zollo/ansible-collections.git#/ansible_collections/zollo/digicert"
pip install -r ~/.ansible/collections/ansible_collections/zollo/digicert/requirements.txt
```

`ansible-builder` reads `requirements.txt` by itself when it builds an execution environment.

## Authentication

Each product has its own API key and environment variables. `DIGICERT_API_KEY` works for all three
when the variable of the product is not set.

| Product | `api_key` | `base_url` |
| --- | --- | --- |
| CertCentral | `DIGICERT_CERTCENTRAL_API_KEY` | `DIGICERT_CERTCENTRAL_BASE_URL` |
| Private CA | `DIGICERT_PRIVATE_CA_API_KEY` | `DIGICERT_PRIVATE_CA_BASE_URL` |
| Trust Lifecycle Manager | `DIGICERT_TLM_API_KEY` | `DIGICERT_TLM_BASE_URL` |

- Every module takes `api_key`, `base_url`, `timeout` and `max_retries`.
- CertCentral modules also take `region`, which is `us` or `eu`.
- Private CA and Trust Lifecycle Manager modules also take `validate_certs`, `ca_path`,
  `client_cert` and `client_key`. A client certificate can replace the API key and needs a
  `clientauth` host in `base_url`.

Keep keys in Ansible Vault or another secret store.

Set the connection once for a whole play with the `certcentral`, `private_ca` and `trust_lifecycle`
action groups:

```yaml
- name: Get a certificate
  hosts: localhost
  gather_facts: false
  module_defaults:
    group/zollo.digicert.certcentral:
      api_key: "{{ certcentral_api_key }}"
  tasks:
    - name: Order it, unless there is an active order
      zollo.digicert.certcentral_order:
        product_name_id: ssl_basic
        common_name: www.example.com
        csr: "{{ lookup('ansible.builtin.file', 'www.example.com.csr') }}"
        organization_id: 123456
        validity_years: 1
        renew_days: 30
      register: result

    - name: Download it once DigiCert has issued it
      zollo.digicert.certcentral_certificate:
        order_id: "{{ result.order.id }}"
        dest: "{{ playbook_dir }}/www.example.com.pem"
        mode: "0644"
      when: result.order.status == 'issued'
```

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

Author: Joe Zollo ([@zollo](https://github.com/zollo))
