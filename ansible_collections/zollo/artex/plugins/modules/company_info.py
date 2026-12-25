#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: company_info
short_description: Get companies from ARTEX
version_added: 1.0.0
description:
  - Get the companies on an ARTEX server, with their scope rules and asset counts.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Only return the company with this name. ARTEX ignores case and extra spaces.
    type: str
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
  - module: zollo.artex.company
"""

EXAMPLES = r"""
- name: Get every company
  zollo.artex.company_info:
    url: https://artex.example.com
    token: "{{ artex_token }}"
  register: result

- name: Get one company
  zollo.artex.company_info:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme
"""

RETURN = r"""
companies:
  description: The companies as ARTEX returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 1
      name: Acme
      asset_count: 12
      scope:
        - id: 4
          company_id: 1
          kind: domain
          domain: acme.example
          raw: acme.example
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.company import company_key


def main() -> None:
    module = AnsibleModule(
        argument_spec={**auth_argument_spec(), "name": {"type": "str"}},
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    name = module.params["name"]

    with artex_client(module) as client:
        companies = client.companies.list()
    if name is not None:
        companies = [c for c in companies if company_key(c["name"]) == company_key(name)]
    module.exit_json(changed=False, companies=companies)


if __name__ == "__main__":
    main()
