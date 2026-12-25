#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: settings
short_description: Change the settings of an ARTEX server
version_added: 1.0.0
description:
  - Read and change the global settings of an ARTEX server.
author:
  - Joe Zollo (@zollo)
options:
  settings:
    description:
      - Settings to change, by the names that ARTEX uses. The others are left alone.
      - Run the module without this option to see every setting and its value.
    type: dict
    default: {}
  secrets:
    description:
      - Settings that ARTEX treats as secret. An empty value removes the setting.
      - A value is sent when ARTEX has none yet, or with O(update_secrets=true).
    type: dict
    suboptions:
      brave_search_api_key:
        description: API key for Brave Search.
        type: str
      tavily_search_api_key:
        description: API key for Tavily.
        type: str
      keenable_search_api_key:
        description: API key for Keenable.
        type: str
      web_search_proxy:
        description: Address of the proxy for web searches.
        type: str
      global_proxy:
        description: Address of the proxy for all outgoing traffic.
        type: str
      proxy_check_url:
        description: Address that the check of a proxy fetches.
        type: str
  update_secrets:
    description:
      - Whether to send O(secrets) even if ARTEX already has a value.
      - ARTEX never returns a stored secret, so the module cannot tell whether it differs. With
        V(true) the task always reports a change.
    type: bool
    default: false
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
- name: Limit how much runs at once
  zollo.artex.settings:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    settings:
      workers: 2
      task_concurrency_enabled: true
      task_concurrency_limit: 3
      noise_profile: quiet

- name: Turn on web search
  zollo.artex.settings:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    settings:
      web_search_enabled: true
      web_search_backend: brave
    secrets:
      brave_search_api_key: "{{ brave_api_key }}"
"""

RETURN = r"""
settings:
  description: Every setting as ARTEX returns it, with secrets masked.
  returned: success
  type: dict
  sample:
    workers: 2
    task_concurrency_enabled: true
    task_concurrency_limit: 3
    noise_profile: quiet
    global_proxy_set: false
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)

# Name of each secret, with the setting that says whether ARTEX has a value for it.
SECRETS = {
    "brave_search_api_key": "brave_key_set",
    "tavily_search_api_key": "tavily_key_set",
    "keenable_search_api_key": "keenable_key_set",
    "web_search_proxy": "web_search_proxy_set",
    "global_proxy": "global_proxy_set",
    "proxy_check_url": "proxy_check_url_set",
}


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "settings": {"type": "dict", "default": {}},
            "secrets": {
                "type": "dict",
                "no_log": True,
                "options": {
                    "brave_search_api_key": {"type": "str", "no_log": True},
                    "tavily_search_api_key": {"type": "str", "no_log": True},
                    "keenable_search_api_key": {"type": "str", "no_log": True},
                    "web_search_proxy": {"type": "str", "no_log": True},
                    "global_proxy": {"type": "str", "no_log": True},
                    "proxy_check_url": {"type": "str", "no_log": True},
                },
            },
            "update_secrets": {"type": "bool", "default": False, "no_log": False},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    wanted, secrets = module.params["settings"], module.params["secrets"] or {}
    misplaced = sorted(SECRETS.keys() & wanted.keys())
    if misplaced:
        module.fail_json(msg=f"Move to the secrets option: {', '.join(misplaced)}")

    with artex_client(module) as client:
        current = client.settings.get()
        unknown = sorted(wanted.keys() - current.keys())
        if unknown:
            # ARTEX ignores a setting that it does not know.
            module.fail_json(msg=f"This server has no such setting: {', '.join(unknown)}")

        changes = {key: value for key, value in wanted.items() if current[key] != value}
        send = {}
        for name, value in secrets.items():
            if value is None:
                continue
            is_set = current.get(SECRETS[name], False)
            if is_set != bool(value) or (value and module.params["update_secrets"]):
                send[name] = value
        diff = {
            "before": {key: current[key] for key in changes},
            "after": changes,
        }
        settings = current
        if (changes or send) and not module.check_mode:
            settings = client.settings.update({**changes, **send})
    module.exit_json(changed=bool(changes or send), settings=settings, diff=diff)


if __name__ == "__main__":
    main()
