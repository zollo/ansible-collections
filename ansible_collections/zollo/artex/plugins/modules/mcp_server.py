#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: mcp_server
short_description: Manage MCP servers in ARTEX
version_added: 1.0.0
description:
  - Create, change and delete the MCP servers whose tools ARTEX agents can use.
  - ARTEX connects to a new server at once, and starts the command of a V(stdio) server.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the server.
    type: str
    required: true
  state:
    description:
      - Whether the server exists.
    type: str
    choices: [present, absent]
    default: present
  transport:
    description:
      - How ARTEX talks to the server. Required to create one.
    type: str
    choices: [stdio, http, sse]
  command:
    description:
      - Program to start on the ARTEX host. Required to create a V(stdio) server.
    type: str
  args:
    description:
      - Arguments of O(command). ARTEX returns them, so do not put secrets here.
    type: list
    elements: str
  env:
    description:
      - Environment variables of O(command), or request headers of an V(http) or V(sse) server.
      - They replace the stored ones. Sent when the names differ, or with O(update_secrets=true).
    type: dict
  update_secrets:
    description:
      - Whether to send O(env) even if ARTEX already has one.
      - ARTEX never returns a stored secret, so the module cannot tell whether it differs. With
        V(true) the task always reports a change.
    type: bool
    default: false
  server_url:
    description:
      - Address of the server. Required to create an V(http) or V(sse) server.
    type: str
  insecure:
    description:
      - Whether ARTEX skips the check of the TLS certificate of O(server_url).
    type: bool
  timeout_seconds:
    description:
      - Seconds ARTEX waits for the server to answer.
    type: int
  enabled:
    description:
      - Whether agents can use the server. A new server is enabled, unless this is V(false).
    type: bool
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.artex.auth
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
  platform:
    platforms: all
"""

EXAMPLES = r"""
- name: Add an MCP server that is reached over HTTP
  zollo.artex.mcp_server:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: scanner
    transport: http
    server_url: https://mcp.example.com/mcp
    env:
      Authorization: "Bearer {{ mcp_token }}"
"""

RETURN = r"""
server:
  description: The server as ARTEX returns it, with the values of its environment masked.
  returned: when the server exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 4
    name: scanner
    transport: http
    url: https://mcp.example.com/mcp
    enabled: true
    tools: [scan, status]
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.entry import find_entry, sync_entry


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "transport": {"type": "str", "choices": ["stdio", "http", "sse"]},
            "command": {"type": "str"},
            "args": {"type": "list", "elements": "str"},
            "env": {"type": "dict", "no_log": True},
            "update_secrets": {"type": "bool", "default": False, "no_log": False},
            "server_url": {"type": "str"},
            "insecure": {"type": "bool"},
            "timeout_seconds": {"type": "int"},
            "enabled": {"type": "bool"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    names = ("transport", "command", "args", "insecure", "timeout_seconds", "enabled")
    fields = {name: params[name] for name in names if params[name] is not None}
    if params["server_url"] is not None:
        fields["url"] = params["server_url"]

    with artex_client(module) as client:
        current = find_entry(module, client.mcp_servers, params["name"])
        secrets = {}
        if params["env"] is not None:
            stored = set((current or {}).get("env") or {})
            if stored != set(params["env"]) or params["update_secrets"]:
                secrets["env"] = {key: str(value) for key, value in params["env"].items()}
        required = ["transport"]
        if current is None:
            fields = {"enabled": True, "args": [], "name": params["name"], **fields}
            required.append("command" if fields.get("transport") == "stdio" else "url")
        result = sync_entry(
            module,
            client.mcp_servers,
            current,
            fields,
            key="server",
            secrets=secrets,
            required=required,
        )
    module.exit_json(**result)


if __name__ == "__main__":
    main()
