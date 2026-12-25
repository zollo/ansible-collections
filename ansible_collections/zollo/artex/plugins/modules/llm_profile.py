#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: llm_profile
short_description: Manage LLM profiles in ARTEX
version_added: 1.0.0
description:
  - Create, change, activate and delete the LLM endpoints that ARTEX agents use.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the profile.
    type: str
    required: true
  state:
    description:
      - Whether the profile exists.
    type: str
    choices: [present, absent]
    default: present
  format:
    description:
      - API that the endpoint speaks. Required to create a profile.
    type: str
    choices: [openai, openai-responses, anthropic, ollama, bedrock-gateway]
  model:
    description:
      - Name of the model. Required to create a profile.
    type: str
  base_url:
    description:
      - Address of the endpoint, if it is not the default one of O(format).
    type: str
  api_key:
    description:
      - API key for the endpoint.
      - Sent when ARTEX has no key for the profile yet, when O(format) or O(base_url) changes, or
        with O(update_secrets=true).
    type: str
  update_secrets:
    description:
      - Whether to send O(api_key) even if ARTEX already has one.
      - ARTEX never returns a stored secret, so the module cannot tell whether it differs. With
        V(true) the task always reports a change.
    type: bool
    default: false
  active:
    description:
      - Set to V(true) to make this the profile that ARTEX uses by default.
      - V(false) changes nothing, because one profile is always active. Activate another instead.
      - ARTEX refuses to delete the active profile.
    type: bool
    default: false
  priority:
    description:
      - Place in the failover order. A higher value goes first.
    type: int
  pool_exclude:
    description:
      - Whether to keep the profile out of the failover order.
    type: bool
  context_window_k:
    description:
      - Context window of the model in thousands of tokens.
    type: int
  max_tokens:
    description:
      - Limit for one reply in tokens. V(0) sends no limit.
    type: int
  reasoning_effort:
    description:
      - Reasoning effort to ask for, such as V(low), V(medium) or V(high). Empty sends none.
    type: str
  streaming:
    description:
      - Whether to stream replies.
    type: bool
  rate_per_minute:
    description:
      - Limit for requests per minute. V(0) means no limit.
    type: float
  request_timeout_seconds:
    description:
      - Seconds to wait for a reply. V(0) uses the setting of the server and V(-1) waits forever.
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
- name: Add a profile and use it by default
  zollo.artex.llm_profile:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: primary
    format: openai
    base_url: https://llm.example.com/v1
    model: my-model
    api_key: "{{ llm_api_key }}"
    active: true
"""

RETURN = r"""
profile:
  description: The profile as ARTEX returns it, without the API key.
  returned: when the profile exists, except in check mode when the task would create it
  type: dict
  sample:
    id: "3"
    name: primary
    format: openai
    base_url: https://llm.example.com/v1
    model: my-model
    is_default: true
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.entry import find_entry, sync_entry

FIELDS = (
    "format",
    "model",
    "base_url",
    "priority",
    "pool_exclude",
    "context_window_k",
    "max_tokens",
    "reasoning_effort",
    "streaming",
    "rate_per_minute",
    "request_timeout_seconds",
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "format": {
                "type": "str",
                "choices": [
                    "openai",
                    "openai-responses",
                    "anthropic",
                    "ollama",
                    "bedrock-gateway",
                ],
            },
            "model": {"type": "str"},
            "base_url": {"type": "str"},
            "api_key": {"type": "str", "no_log": True},
            "update_secrets": {"type": "bool", "default": False, "no_log": False},
            "active": {"type": "bool", "default": False},
            "priority": {"type": "int"},
            "pool_exclude": {"type": "bool"},
            "context_window_k": {"type": "int"},
            "max_tokens": {"type": "int", "no_log": False},
            "reasoning_effort": {"type": "str"},
            "streaming": {"type": "bool"},
            "rate_per_minute": {"type": "float"},
            "request_timeout_seconds": {"type": "int"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    fields = {name: params[name] for name in FIELDS if params[name] is not None}

    with artex_client(module) as client:
        profiles = client.llm_profiles
        current = find_entry(module, profiles, params["name"])
        secrets = {}
        if params["api_key"]:
            moved = current and any(
                name in fields and fields[name] != current.get(name, "")
                for name in ("format", "base_url")
            )
            if not current or moved or not current.get("api_key_hint") or params["update_secrets"]:
                secrets["api_key"] = params["api_key"]
        if current is None:
            fields["name"] = params["name"]
        result = sync_entry(
            module,
            profiles,
            current,
            fields,
            key="profile",
            secrets=secrets,
            required=("format", "model"),
        )

        activate = params["state"] == "present" and params["active"]
        if activate and not (current and current["is_default"]):
            result["changed"] = True
            diff = result.setdefault("diff", {"before": {}, "after": {}})
            diff["before"] = {**diff["before"], "is_default": False}
            diff["after"] = {**diff["after"], "is_default": True}
            if not module.check_mode:
                profiles.activate(result["profile"]["id"])
                result["profile"] = profiles.get(result["profile"]["id"])
    module.exit_json(**result)


if __name__ == "__main__":
    main()
