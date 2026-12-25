# zollo.digicert

Wraps `digicert` from [digicert-python](https://github.com/zollo/digicert-python). The conventions
and commands are in the `CLAUDE.md` at the repository root. No modules or roles exist yet.

- The SDK has one client per product. Start module names with `certcentral_`, `private_ca_` or
  `trust_lifecycle_`.
- `list(...)` returns one page. Use `iter(...)` to read every entry.
- Ordering or issuing a certificate can cost money and cannot be undone, and neither call is
  idempotent. Look for a matching valid certificate first, and never test against a live account.
