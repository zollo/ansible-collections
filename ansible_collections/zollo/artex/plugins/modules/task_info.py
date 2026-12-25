#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: task_info
short_description: Get penetration test tasks from ARTEX
version_added: 1.0.0
description:
  - Get the tasks of an ARTEX server, with their status and the number of findings by severity.
author:
  - Joe Zollo (@zollo)
options:
  task_id:
    description:
      - Only return the task with this ID.
    type: str
  name:
    description:
      - Only return the tasks with this name.
    type: str
  company_id:
    description:
      - Only return the tasks of this company.
    type: int
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.artex.auth
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  platform:
    platforms: all
seealso:
  - module: zollo.artex.task
"""

EXAMPLES = r"""
- name: Get every task of a company
  zollo.artex.task_info:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    company_id: 1
  register: result

- name: Show the tasks that are still running
  ansible.builtin.debug:
    msg: "{{ result.tasks | selectattr('status', 'equalto', 'running') | map(attribute='name') }}"
"""

RETURN = r"""
tasks:
  description: The tasks as ARTEX returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: "3"
      name: Acme shop, week 2
      status: done
      paused: false
      goals_total: 2
      goals_met: 1
      findings: {critical: 0, high: 1, medium: 2, low: 0}
"""

import contextlib

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)

# artex_client() reports a missing SDK.
with contextlib.suppress(ImportError):
    from artex_client import NotFoundError


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "task_id": {"type": "str"},
            "name": {"type": "str"},
            "company_id": {"type": "int"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        mutually_exclusive=[("task_id", "name"), ("task_id", "company_id")],
        supports_check_mode=True,
    )
    task_id, name = module.params["task_id"], module.params["name"]

    with artex_client(module) as client:
        if task_id is None:
            tasks = client.tasks.list(company=module.params["company_id"])
        else:
            try:
                tasks = [client.tasks.get(task_id)]
            except NotFoundError:
                tasks = []
    if name is not None:
        tasks = [task for task in tasks if task["name"] == name.strip()]
    module.exit_json(changed=False, tasks=tasks)


if __name__ == "__main__":
    main()
