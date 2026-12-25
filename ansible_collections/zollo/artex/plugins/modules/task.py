#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: task
short_description: Manage penetration test tasks in ARTEX
version_added: 1.0.0
description:
  - Create, change, pause, resume and delete the tasks of an ARTEX server.
  - Creating a task starts a penetration test at once. Only name targets that you are authorized
    to test.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the task. Without O(task_id) it selects the task, so it must be unique.
      - With O(task_id) it is the new name of that task.
      - A finished task keeps its name. Use another name to start another test.
    type: str
  task_id:
    description:
      - ID of an existing task.
    type: str
  state:
    description:
      - V(present) creates the task if it does not exist, and does not pause or resume it.
      - V(running) does the same and also resumes the task if it is paused.
      - V(paused) pauses an existing task. A new task starts at once, so the module fails when the
        task does not exist.
      - V(absent) deletes the task.
      - V(running) and V(paused) leave a finished task as it is.
    type: str
    choices: [present, running, paused, absent]
    default: present
  goal:
    description:
      - What to test and what counts as success. Required to create a task.
      - ARTEX refuses a goal under 80 characters or one that names no target.
      - Only used to create a task.
    type: str
  description:
    description:
      - Description of the task. Only used to create a task.
    type: str
  company_ids:
    description:
      - IDs of the companies whose scope the task uses. Only used to create a task.
    type: list
    elements: int
  llm_profile_ids:
    description:
      - IDs of the LLM profiles to use, in order. ARTEX uses its active profile if not set.
      - Only used to create a task.
    type: list
    elements: int
  time_limit:
    description:
      - Seconds until ARTEX stops the task. There is no limit if not set.
      - Only used to create a task.
    type: int
  category_id:
    description:
      - ID of the category of the task. V(0) takes the task out of its category.
    type: int
  pinned:
    description:
      - Whether the task is pinned in the panel.
    type: bool
  target_gate:
    description:
      - Whether the task may only test approved targets.
      - If not set, ARTEX turns it on for a new task with O(company_ids) and off for other tasks.
    type: bool
  delete_data:
    description:
      - Kinds of data the task produced that are deleted with it. The rest is kept.
      - Only used with O(state=absent).
    type: list
    elements: str
    choices: [assets, traffic, files, findings, llm_records]
    default: []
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
seealso:
  - module: zollo.artex.task_info
  - module: zollo.artex.finding_info
"""

EXAMPLES = r"""
- name: Start a penetration test
  zollo.artex.task:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme shop, week 2
    goal: >-
      Assess https://shop.acme.example for authentication bypass. Success is a reproducible
      request that reaches an authenticated page without valid credentials.
    company_ids: [1]
    time_limit: 14400
  register: pentest

- name: Wait until the test has finished
  zollo.artex.task_info:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    task_id: "{{ pentest.task.id }}"
  register: result
  until: result.tasks[0].status in ['done', 'failed', 'timeout']
  retries: 240
  delay: 60

- name: Pause a test
  zollo.artex.task:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme shop, week 2
    state: paused

- name: Delete a test with its traffic and files
  zollo.artex.task:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme shop, week 2
    state: absent
    delete_data: [traffic, files]
"""

RETURN = r"""
task:
  description: The task as ARTEX returns it.
  returned: when the task exists, except in check mode when the task would be created
  type: dict
  sample:
    id: "3"
    name: Acme shop, week 2
    status: running
    paused: false
    pinned: false
    company_ids: [1]
    findings: {critical: 0, high: 1, medium: 2, low: 0}
"""

import contextlib
import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)

# artex_client() reports a missing SDK.
with contextlib.suppress(ImportError):
    from artex_client import NotFoundError

if t.TYPE_CHECKING:
    from artex_client import ArtexClient

FINISHED = ("done", "failed", "timeout")
DATA_KINDS = ["assets", "traffic", "files", "findings", "llm_records"]


def find_task(module: AnsibleModule, client: ArtexClient) -> dict[str, t.Any] | None:
    """Return the task with the given ID, or else the one with the given name."""
    task_id, name = module.params["task_id"], module.params["name"]
    if task_id is not None:
        try:
            return client.tasks.get(task_id)
        except NotFoundError:
            return None
    found = [task for task in client.tasks.list() if task["name"] == name.strip()]
    if len(found) > 1:
        ids = ", ".join(task["id"] for task in found)
        module.fail_json(msg=f"Several tasks are named {name!r}. Set task_id to one of: {ids}")
    return found[0] if found else None


def create_task(module: AnsibleModule, client: ArtexClient) -> dict[str, t.Any]:
    params = module.params
    if params["task_id"] is not None:
        module.fail_json(msg=f"Task {params['task_id']} does not exist. Set name to create a task.")
    if params["state"] == "paused":
        module.fail_json(
            msg=f"Task {params['name']!r} does not exist, and ARTEX starts a new task at once. "
            "Create it with state=running first."
        )
    if not params["goal"]:
        module.fail_json(msg=f"Task {params['name']!r} does not exist. Set goal to create it.")

    fields = {
        "name": params["name"].strip(),
        "goal": params["goal"],
        "description": params["description"],
        "company_ids": params["company_ids"],
        "llm_profile_ids": params["llm_profile_ids"],
        "timeout_seconds": params["time_limit"],
        "category_id": params["category_id"] or None,
        "target_gate": params["target_gate"],
    }
    fields = {key: value for key, value in fields.items() if value is not None}
    result: dict[str, t.Any] = {"changed": True, "diff": {"before": {}, "after": fields}}
    if params["pinned"]:
        result["diff"]["after"] = {**fields, "pinned": True}
    if not module.check_mode:
        result["task"] = client.tasks.create(fields)
        if params["pinned"]:
            result["task"] = client.tasks.update(result["task"]["id"], pinned=True)
    return result


def update_task(
    module: AnsibleModule, client: ArtexClient, task: dict[str, t.Any]
) -> dict[str, t.Any]:
    params = module.params
    wanted = {key: params[key] for key in ("pinned", "target_gate") if params[key] is not None}
    if params["name"]:
        wanted["name"] = params["name"].strip()
    fields = {key: value for key, value in wanted.items() if task.get(key) != value}

    after = dict(fields)
    move = params["category_id"] is not None and params["category_id"] != (
        task.get("category_id") or 0
    )
    if move:
        after["category_id"] = params["category_id"] or None

    action = None
    if task["status"] not in FINISHED:
        if params["state"] == "paused" and not task["paused"]:
            action, after["paused"] = "pause", True
        elif params["state"] == "running" and task["paused"]:
            action, after["paused"] = "resume", False

    if not after:
        return {"changed": False, "task": task}
    result = {
        "changed": True,
        "task": task,
        "diff": {"before": {key: task.get(key) for key in after}, "after": after},
    }
    if not module.check_mode:
        # Pause first and resume last, so that the other changes apply before the test goes on.
        if action == "pause":
            client.tasks.pause(task["id"])
        if fields:
            client.tasks.update(task["id"], fields)
        if move:
            client.tasks.set_category(task["id"], after["category_id"])
        if action == "resume":
            client.tasks.resume(task["id"])
        result["task"] = client.tasks.get(task["id"])
    return result


def delete_task(
    module: AnsibleModule, client: ArtexClient, task: dict[str, t.Any]
) -> dict[str, t.Any]:
    if not module.check_mode:
        flags = {f"delete_{kind}": True for kind in module.params["delete_data"]}
        client.tasks.delete(task["id"], **flags)
    before = {key: task[key] for key in ("id", "name", "status")}
    return {"changed": True, "diff": {"before": before, "after": {}}}


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str"},
            "task_id": {"type": "str"},
            "state": {
                "type": "str",
                "choices": ["present", "running", "paused", "absent"],
                "default": "present",
            },
            "goal": {"type": "str"},
            "description": {"type": "str"},
            "company_ids": {"type": "list", "elements": "int"},
            "llm_profile_ids": {"type": "list", "elements": "int"},
            "time_limit": {"type": "int"},
            "category_id": {"type": "int"},
            "pinned": {"type": "bool"},
            "target_gate": {"type": "bool"},
            "delete_data": {
                "type": "list",
                "elements": "str",
                "choices": DATA_KINDS,
                "default": [],
            },
        },
        required_one_of=[*AUTH_REQUIRED_ONE_OF, ("name", "task_id")],
        supports_check_mode=True,
    )

    with artex_client(module) as client:
        task = find_task(module, client)
        if module.params["state"] == "absent":
            result = delete_task(module, client, task) if task else {"changed": False}
        elif task:
            result = update_task(module, client, task)
        else:
            result = create_task(module, client)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
