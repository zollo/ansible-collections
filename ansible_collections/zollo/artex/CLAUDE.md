# zollo.artex

Wraps `artex_client` from [artex-python](https://github.com/zollo/artex-python). The conventions and
commands are in the `CLAUDE.md` at the repository root. No roles exist yet.

Modules: `company`, `company_info`, `task`, `task_info`, `finding` and `finding_info`.

- `client.<resource>` has `list`, `get`, `create`, `update` and `delete`. The SDK's
  [resource table](https://github.com/zollo/artex-python/blob/main/docs/reference/resource-table.md)
  says which of them each resource supports.
- Some resources exist on ARTEX070 only. The SDK raises `UnsupportedOperationError` elsewhere, which
  `artex_client` turns into a module failure.
- The API masks stored secrets, so a module cannot compare them. Document how it handles that.
- `assets.create` returns success even when it rejects an entry. Check `errors` in the result.
- Creating a task starts a penetration test. Never run one against a real server to test a module.
- `findings.list(task=...)` ignores the other filters and returns node IDs. Use `task_id=...`.
- The unit tests run each module's `main()` against the in-memory server in
  `tests/unit/plugins/modules/conftest.py`. Extend it for a new resource.
