# zollo.digicert

Wraps `digicert` from [digicert-python](https://github.com/zollo/digicert-python). The conventions
and commands are in the `CLAUDE.md` at the repository root. No roles exist yet.

- `certcentral_order` finds an existing order by its names, or by `alternative_order_id`, and
  reissues or renews with `renew_days`. The other `certcentral_` modules follow the resource.
- `private_ca_certificate` and `trust_lifecycle_certificate` keep a file valid. All the logic is in
  `ensure_certificate` in `plugins/module_utils/certificate_file.py`. The modules only tell it how to
  look up and issue a certificate.
- The other modules end in `_info` and only read.
- The SDK has one client per product. Start module names with `certcentral_`, `private_ca_` or
  `trust_lifecycle_`.
- `list(...)` returns one page. Use `iter(...)` to read every entry.
- Ordering or issuing a certificate can cost money and cannot be undone, and neither call is
  idempotent. Look for a matching valid certificate first, and never test against a live account.
- An order usually outlives its certificate, because a certificate lasts 199 days at most. While the
  order is valid, a reissue is part of it. A renewal is a new order.
- DigiCert publishes OpenAPI files for
  [Private CA](https://dev.digicert.com/api-reference/openapi/digicert-private-ca.json) and
  [Trust Lifecycle Manager](https://dev.digicert.com/api-reference/openapi/trust-lifecycle.json).
  Check field names there.
- The unit tests run each module's `main()` against the in-memory server in
  `tests/unit/plugins/modules/conftest.py`. Extend it for a new resource.

## Integration tests

They need test accounts and have not been run yet. Copy
`tests/integration/integration_config.yml.template` to `integration_config.yml`, fill in the products
to test, and run `ansible-test integration --venv --python 3.14`. The CertCentral test only reads.
