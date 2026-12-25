# zollo.digicert

Wraps `digicert` from [digicert-python](https://github.com/zollo/digicert-python). The conventions
and commands are in the `CLAUDE.md` at the repository root. No roles exist yet.

Modules, all for CertCentral: `certcentral_order`, `certcentral_order_info`,
`certcentral_certificate`, `certcentral_domain` and `certcentral_domain_info`.

- The SDK has one client per product. Start module names with `certcentral_`, `private_ca_` or
  `trust_lifecycle_`.
- `list(...)` returns one page. Use `iter(...)` to read every entry.
- Ordering or issuing a certificate can cost money and cannot be undone, and neither call is
  idempotent. Look for a matching valid certificate first, and never test against a live account.
- An order usually outlives its certificate. A certificate that is about to expire needs a reissue
  while the order is valid, and a new order only after that. No module does either yet.
- The unit tests run each module's `main()` against the in-memory server in
  `tests/unit/plugins/modules/conftest.py`. Extend it for a new resource.
