# zollo.digicert

Ansible collection for DigiCert CertCentral, DigiCert ONE Private CA and Trust Lifecycle Manager.
It uses the [digicert-python](https://github.com/zollo/digicert-python) SDK.

## Included content

The collection has the shared authentication code. It has no modules or roles yet.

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

## Release notes

See the [changelog](CHANGELOG.rst).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

Author: Joe Zollo ([@zollo](https://github.com/zollo))
