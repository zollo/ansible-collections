#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_organization_info
short_description: Get organizations from DigiCert CertCentral
version_added: 1.0.0
description:
  - Get the organizations of the account, for example to find the ID that an order needs.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Only return the organization with this name.
    type: str
  status:
    description:
      - Only return organizations with this status.
    type: str
    choices: [active, inactive]
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.digicert.auth
  - zollo.digicert.auth.certcentral
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  platform:
    platforms: all
"""

EXAMPLES = r"""
- name: Find the ID of an organization
  zollo.digicert.certcentral_organization_info:
    api_key: "{{ certcentral_api_key }}"
    name: Example Inc.
    status: active
  register: result

- name: Show it
  ansible.builtin.debug:
    msg: "{{ result.organizations[0].id }}"
"""

RETURN = r"""
organizations:
  description: The organizations as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 123456
      name: Example Inc.
      status: active
      is_active: true
      country: us
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **certcentral_argument_spec(),
            "name": {"type": "str"},
            "status": {"type": "str", "choices": ["active", "inactive"]},
        },
        supports_check_mode=True,
    )
    name = module.params["name"]
    filters = {"search": name, "status": module.params["status"]}

    with certcentral_client(module) as client:
        organizations = list(client.organizations.iter(filters=filters))
    if name:
        # The search also finds names that only contain this one.
        organizations = [o for o in organizations if o["name"].lower() == name.lower()]
    module.exit_json(changed=False, organizations=organizations)


if __name__ == "__main__":
    main()
