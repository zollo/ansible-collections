#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: task_template
short_description: Manage task templates in ARTEX
version_added: 1.0.0
description:
  - Create, change and delete the templates that the ARTEX panel offers for new tasks.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the template. ARTEX ignores case and extra spaces when it compares names.
    type: str
    required: true
  state:
    description:
      - Whether the template exists.
    type: str
    choices: [present, absent]
    default: present
  description:
    description:
      - Description that a task from the template starts with.
    type: str
  goal:
    description:
      - Goal that a task from the template starts with.
    type: str
  category_id:
    description:
      - ID of the category for tasks from the template. V(0) removes the category.
    type: int
  intercept_rules:
    description:
      - Rules for the assets that tasks from the template may test. They replace the stored rules.
    type: list
    elements: dict
    suboptions:
      action:
        description:
          - V(block) forbids a matching asset.
          - When there is any V(allow) rule, only assets that match one may be tested.
        type: str
        choices: [block, allow]
        default: block
      kind:
        description:
          - How O(intercept_rules[].pattern) is compared.
        type: str
        choices:
          - exact_domain
          - domain_suffix
          - fuzzy_domain
          - exact_ip
          - fuzzy_ip
          - cidr
          - exact_url
          - fuzzy_url
        required: true
      pattern:
        description:
          - The domain, address, network or URL.
        type: str
        required: true
      note:
        description:
          - Why the rule exists.
        type: str
        default: ""
      enabled:
        description:
          - Whether the rule is in force.
        type: bool
        default: true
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
- name: Create a template for web tests
  zollo.artex.task_template:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Web baseline
    goal: >-
      Assess https://TARGET for authentication bypass and injection. Success is a reproducible
      request that shows the flaw.
    intercept_rules:
      - kind: domain_suffix
        pattern: payments.example.com
        note: Third party, out of scope
"""

RETURN = r"""
template:
  description: The template as ARTEX returns it.
  returned: when the template exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 5
    name: Web baseline
    description: ""
    category_id: null
    intercept_rules: []
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.entry import (
    ASSET_RULE_KINDS,
    find_entry,
    normalize_pattern,
    sync_entry,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "description": {"type": "str"},
            "goal": {"type": "str"},
            "category_id": {"type": "int"},
            "intercept_rules": {
                "type": "list",
                "elements": "dict",
                "options": {
                    "action": {"type": "str", "choices": ["block", "allow"], "default": "block"},
                    "kind": {"type": "str", "choices": ASSET_RULE_KINDS, "required": True},
                    "pattern": {"type": "str", "required": True},
                    "note": {"type": "str", "default": ""},
                    "enabled": {"type": "bool", "default": True},
                },
            },
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    fields = {
        key: params[key].strip() for key in ("description", "goal") if params[key] is not None
    }
    if params["category_id"] is not None:
        fields["category_id"] = params["category_id"] or None
    if params["intercept_rules"] is not None:
        fields["intercept_rules"] = [
            {**rule, "pattern": normalize_pattern(rule["kind"], rule["pattern"])}
            for rule in params["intercept_rules"]
        ]

    with artex_client(module) as client:
        current = find_entry(module, client.task_templates, params["name"], ignore_case=True)
        if current:
            current["intercept_rules"] = current.get("intercept_rules") or []
        else:
            fields["name"] = params["name"]
        result = sync_entry(module, client.task_templates, current, fields, key="template")
    module.exit_json(**result)


if __name__ == "__main__":
    main()
