#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: task_category
short_description: Manage task categories in ARTEX
version_added: 1.0.0
description:
  - Create and delete the categories that group tasks in the ARTEX panel.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the category. ARTEX ignores case and extra spaces when it compares names.
    type: str
    required: true
  state:
    description:
      - Whether the category exists.
    type: str
    choices: [present, absent]
    default: present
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
- name: Create a category
  zollo.artex.task_category:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: External
  register: external

- name: Move a task into it
  zollo.artex.task:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme shop
    category_id: "{{ external.category.id }}"
"""

RETURN = r"""
category:
  description: The category as ARTEX returns it.
  returned: when the category exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 2
    name: External
    task_count: 4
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
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    name = module.params["name"]

    with artex_client(module) as client:
        current = find_entry(module, client.task_categories, name, ignore_case=True)
        # The name is all a category has, so an existing one never needs an update.
        fields = {} if current else {"name": name}
        result = sync_entry(module, client.task_categories, current, fields, key="category")
    module.exit_json(**result)


if __name__ == "__main__":
    main()
