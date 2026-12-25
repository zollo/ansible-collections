# zollo.artex

Wraps `artex_client` from [artex-python](https://github.com/zollo/artex-python). The conventions and
commands are in the `CLAUDE.md` at the repository root. No roles exist yet.

- `company`, `task` and `finding` manage the work, each with an `_info` module.
- `asset_intercept_rule`, `intercept_rule`, `llm_profile`, `mcp_server`, `notify_channel`,
  `task_category` and `task_template` manage configuration. They only turn their options into
  fields. `sync_entry` in `plugins/module_utils/entry.py` does the rest, so use it for the next one.
- `settings` manages the settings of the server.

- `client.<resource>` has `list`, `get`, `create`, `update` and `delete`. The SDK's
  [resource table](https://github.com/zollo/artex-python/blob/main/docs/reference/resource-table.md)
  says which of them each resource supports.
- Some resources exist on ARTEX070 only. The SDK raises `UnsupportedOperationError` elsewhere, which
  `artex_client` turns into a module failure.
- The API masks stored secrets, so a module cannot compare them. Send one when ARTEX has none yet,
  and otherwise only with `update_secrets: true`. Do not add another convention.
- `assets.create` returns success even when it rejects an entry. Check `errors` in the result.
- Creating a task starts a penetration test. Only test modules against the throwaway server below.
- `findings.list(task=...)` ignores the other filters and returns node IDs. Use `task_id=...`.
- The unit tests run each module's `main()` against the in-memory server in
  `tests/unit/plugins/modules/conftest.py`. Extend it for a new resource.

## Integration tests

They need Docker. The server they use has no LLM and no internet access, so its tasks do nothing.

```bash
python tests/integration/server/start.py     # needs the SDK: pip install -r requirements.txt
ansible-test integration --venv --python 3.14
docker compose --file tests/integration/server/compose.yml down --volumes
```

To use another server, copy `tests/integration/integration_config.yml.template`. The unit tests and
integration tests of a module both belong in the pull request that adds it.
