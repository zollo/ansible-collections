#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: notify_channel
short_description: Manage notification channels in ARTEX
version_added: 1.0.0
description:
  - Create, change and delete the channels that ARTEX sends findings to.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the channel. It must be unique for the module to find it.
    type: str
    required: true
  state:
    description:
      - Whether the channel exists.
    type: str
    choices: [present, absent]
    default: present
  kind:
    description:
      - Service the channel sends to, such as V(slack), V(teams), V(telegram), V(email) or
        V(webhook). Required to create a channel.
    type: str
  config:
    description:
      - Settings of the channel that are not secret, such as the V(host) of an V(email) channel.
        Other settings are kept.
    type: dict
  secrets:
    description:
      - Settings of the channel that are secret, such as V(webhook), V(bot_token) or V(password).
        ARTEX treats the address of a webhook as a secret too.
      - Sent when ARTEX does not have one of them yet, when O(config) changes, or with
        O(update_secrets=true).
    type: dict
  update_secrets:
    description:
      - Whether to send O(secrets) even if ARTEX already has one.
      - ARTEX never returns a stored secret, so the module cannot tell whether it differs. With
        V(true) the task always reports a change.
    type: bool
    default: false
  mode:
    description:
      - Whether to send each finding at once or a regular summary.
    type: str
    choices: [realtime, digest]
  filter:
    description:
      - Which findings to send. Settings that are not listed are kept.
    type: dict
    suboptions:
      min_severity:
        description:
          - Lowest severity to send.
        type: str
        choices: [low, medium, high, critical]
      task_ids:
        description:
          - Only send findings of these tasks. An empty list sends those of every task.
        type: list
        elements: int
      on_status_change:
        description:
          - Whether to send a message when the status of a finding changes.
        type: bool
  rate_per_min:
    description:
      - Most messages to send per minute. V(0) means no limit.
    type: int
  enabled:
    description:
      - Whether the channel is in use.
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
- name: Send serious findings to Slack
  zollo.artex.notify_channel:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: security team
    kind: slack
    secrets:
      webhook: "{{ slack_webhook }}"
    filter:
      min_severity: high
"""

RETURN = r"""
channel:
  description: The channel as ARTEX returns it, with its secrets masked.
  returned: when the channel exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 1
    name: security team
    kind: slack
    enabled: true
    mode: realtime
    filter:
      min_severity: high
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
            "kind": {"type": "str"},
            "config": {"type": "dict"},
            "secrets": {"type": "dict", "no_log": True},
            "update_secrets": {"type": "bool", "default": False, "no_log": False},
            "mode": {"type": "str", "choices": ["realtime", "digest"]},
            "filter": {
                "type": "dict",
                "options": {
                    "min_severity": {
                        "type": "str",
                        "choices": ["low", "medium", "high", "critical"],
                    },
                    "task_ids": {"type": "list", "elements": "int"},
                    "on_status_change": {"type": "bool"},
                },
            },
            "rate_per_min": {"type": "int"},
            "enabled": {"type": "bool"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    names = ("kind", "mode", "rate_per_min", "enabled")
    fields = {name: params[name] for name in names if params[name] is not None}

    with artex_client(module) as client:
        current = find_entry(module, client.notify_channels, params["name"])
        stored = current or {"config": {}, "filter": {}}
        if params["filter"]:
            wanted = {key: value for key, value in params["filter"].items() if value is not None}
            fields["filter"] = {**stored["filter"], **wanted}

        config, secrets = params["config"] or {}, params["secrets"] or {}
        if any(stored["config"].get(key) != value for key, value in config.items()):
            fields["config"] = {**stored["config"], **config}
        send = "config" in fields or secrets.keys() - stored["config"].keys()
        hidden = {}
        if secrets and (send or params["update_secrets"]):
            # The API takes both kinds of settings in one field.
            hidden["config"] = {**fields.get("config", {}), **secrets}

        if current is None:
            fields["name"] = params["name"]
        result = sync_entry(
            module,
            client.notify_channels,
            current,
            fields,
            key="channel",
            secrets=hidden,
            required=("kind",),
        )
    module.exit_json(**result)


if __name__ == "__main__":
    main()
