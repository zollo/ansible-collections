#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: private_ca_authority_info
short_description: Get CAs from DigiCert ONE Private CA
version_added: 1.0.0
description:
  - Get the certificate authorities, for example to find the ID of the one that issues.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Only return the CA with this name.
    type: str
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.digicert.auth
  - zollo.digicert.auth.one
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  platform:
    platforms: all
seealso:
  - module: zollo.digicert.private_ca_certificate
"""

EXAMPLES = r"""
- name: Find the ID of an issuing CA
  zollo.digicert.private_ca_authority_info:
    api_key: "{{ private_ca_api_key }}"
    name: Example Issuing CA
  register: result
"""

RETURN = r"""
authorities:
  description: The authorities as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 1A2B3C4D5E6F1A2B3C4D5E6F1A2B3C4D
      name: Example Issuing CA
      status: active
      hosted_type: online
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    ONE_REQUIRED_BY,
    ONE_REQUIRED_ONE_OF,
    private_ca_argument_spec,
    private_ca_client,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **private_ca_argument_spec(),
            "name": {"type": "str"},
        },
        required_one_of=ONE_REQUIRED_ONE_OF,
        required_by=ONE_REQUIRED_BY,
        supports_check_mode=True,
    )
    name = module.params["name"]

    with private_ca_client(module) as client:
        authorities = list(client.cas.iter())
    if name:
        authorities = [ca for ca in authorities if ca["name"] == name]
    module.exit_json(changed=False, authorities=authorities)


if __name__ == "__main__":
    main()
