#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: intercept_rule
short_description: Manage command approval rules in ARTEX
version_added: 1.0.0
description:
  - Create, change and delete the rules that allow, deny or ask for approval of what agents do.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the rule. It must be unique for the module to find it.
    type: str
    required: true
  state:
    description:
      - Whether the rule exists.
    type: str
    choices: [present, absent]
    default: present
  action:
    description:
      - What happens when the rule matches. V(ask) waits for a person to decide.
      - Required to create a rule.
    type: str
    choices: [allow, deny, ask]
  pattern:
    description:
      - What the rule matches. Required to create a rule.
      - With O(match_type=argv) it is a JSON array of command words, such as V(["git", "push"]).
        Quote it, so that Ansible passes it as text.
    type: str
  match_type:
    description:
      - How O(pattern) is compared. A new rule uses V(string) if not set.
    type: str
    choices: [string, regex, argv]
  match_target:
    description:
      - Whether to compare with the name of the tool or with its input, such as a command.
      - A new rule uses V(tool_input) if not set.
    type: str
    choices: [tool_name, tool_input]
  decision_message:
    description:
      - Text to show with the decision.
    type: str
  priority:
    description:
      - Order of the rule among the others.
    type: int
  enabled:
    description:
      - Whether the rule is in force. A new rule is, unless this is V(false).
    type: bool
  timeout_action:
    description:
      - What to do when nobody decides within O(timeout_seconds). V(none) waits without a limit.
    type: str
    choices: [none, allow, deny]
  timeout_seconds:
    description:
      - Seconds to wait for a decision.
    type: int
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
- name: Ask before an agent runs sqlmap with a dump option
  zollo.artex.intercept_rule:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: sqlmap dump
    match_type: regex
    pattern: 'sqlmap\b.*--dump'
    action: ask
    decision_message: Dumping data needs approval
    timeout_action: deny
    timeout_seconds: 900
"""

RETURN = r"""
rule:
  description: The rule as ARTEX returns it.
  returned: when the rule exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 12
    name: sqlmap dump
    enabled: true
    priority: 0
    match_target: tool_input
    match_type: regex
    pattern: 'sqlmap\b.*--dump'
    action: ask
    message: Dumping data needs approval
    timeout_enabled: true
    timeout_seconds: 900
    timeout_action: deny
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.entry import find_entry, sync_entry

DEFAULTS = {"enabled": True, "match_target": "tool_input", "match_type": "string"}


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "action": {"type": "str", "choices": ["allow", "deny", "ask"]},
            "pattern": {"type": "str"},
            "match_type": {"type": "str", "choices": ["string", "regex", "argv"]},
            "match_target": {"type": "str", "choices": ["tool_name", "tool_input"]},
            "decision_message": {"type": "str"},
            "priority": {"type": "int"},
            "enabled": {"type": "bool"},
            "timeout_action": {"type": "str", "choices": ["none", "allow", "deny"]},
            "timeout_seconds": {"type": "int"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        required_if=[
            ("timeout_action", "allow", ("timeout_seconds",)),
            ("timeout_action", "deny", ("timeout_seconds",)),
        ],
        supports_check_mode=True,
    )
    params = module.params
    names = (
        "action",
        "pattern",
        "match_type",
        "match_target",
        "priority",
        "enabled",
        "timeout_seconds",
    )
    fields = {name: params[name] for name in names if params[name] is not None}
    if params["decision_message"] is not None:
        fields["message"] = params["decision_message"]
    if params["timeout_action"] == "none":
        fields["timeout_enabled"] = False
    elif params["timeout_action"]:
        fields.update(timeout_enabled=True, timeout_action=params["timeout_action"])

    with artex_client(module) as client:
        current = find_entry(module, client.intercept_rules, params["name"])
        if current is None:
            fields = {**DEFAULTS, "name": params["name"], **fields}
        result = sync_entry(
            module,
            client.intercept_rules,
            current,
            fields,
            key="rule",
            required=("action", "pattern"),
        )
    module.exit_json(**result)


if __name__ == "__main__":
    main()
