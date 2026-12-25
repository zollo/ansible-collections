#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: asset_intercept_rule
short_description: Manage the assets that ARTEX must not test
version_added: 1.0.0
description:
  - Create, change and delete the global rules that keep every task away from an asset.
author:
  - Joe Zollo (@zollo)
options:
  kind:
    description:
      - How O(pattern) is compared. Together they identify the rule.
      - V(domain_suffix) matches a domain and its subdomains. The V(fuzzy_*) kinds match a part
        of the name, address or URL.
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
  state:
    description:
      - Whether the rule exists.
    type: str
    choices: [present, absent]
    default: present
  note:
    description:
      - Why the rule exists.
    type: str
  enabled:
    description:
      - Whether the rule is in force. A new rule is, unless this is V(false).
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
- name: Never test the production network
  zollo.artex.asset_intercept_rule:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    kind: cidr
    pattern: 10.20.0.0/16
    note: Production
"""

RETURN = r"""
rule:
  description: The rule as ARTEX returns it.
  returned: when the rule exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 7
    kind: cidr
    pattern: 10.20.0.0/16
    note: Production
    enabled: true
    builtin: false
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.entry import (
    ASSET_RULE_KINDS,
    normalize_pattern,
    sync_entry,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "kind": {"type": "str", "choices": ASSET_RULE_KINDS, "required": True},
            "pattern": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "note": {"type": "str"},
            "enabled": {"type": "bool"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    identity = {
        "kind": params["kind"],
        "pattern": normalize_pattern(params["kind"], params["pattern"]),
    }
    fields = {key: params[key] for key in ("note", "enabled") if params[key] is not None}

    with artex_client(module) as client:
        rules = client.asset_intercept_rules
        found = [r for r in rules.list() if {key: r[key] for key in identity} == identity]
        current = found[0] if found else None
        if current is None:
            fields = {"enabled": True, **identity, **fields}
        result = sync_entry(module, rules, current, fields, key="rule")
    module.exit_json(**result)


if __name__ == "__main__":
    main()
