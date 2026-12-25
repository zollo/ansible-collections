#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: trust_lifecycle_profile_info
short_description: Get certificate profiles from DigiCert Trust Lifecycle Manager
version_added: 1.0.0
description:
  - Get the certificate profiles, for example to find the ID that a certificate needs.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Only return the profile with this name.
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
  - module: zollo.digicert.trust_lifecycle_certificate
"""

EXAMPLES = r"""
- name: Find the ID of a profile
  zollo.digicert.trust_lifecycle_profile_info:
    api_key: "{{ tlm_api_key }}"
    name: Web servers
  register: result
"""

RETURN = r"""
profiles:
  description: The profiles as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 36f011b7-5fa1-4c6d-83f3-ee59c4d54bb0
      name: Web servers
      status: Active
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    ONE_REQUIRED_BY,
    ONE_REQUIRED_ONE_OF,
    trust_lifecycle_argument_spec,
    trust_lifecycle_client,
)

PAGE_SIZE = 100


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **trust_lifecycle_argument_spec(),
            "name": {"type": "str"},
        },
        required_one_of=ONE_REQUIRED_ONE_OF,
        required_by=ONE_REQUIRED_BY,
        supports_check_mode=True,
    )
    name = module.params["name"]

    profiles = []
    with trust_lifecycle_client(module) as client:
        while True:
            page = client.profiles.list(offset=len(profiles), limit=PAGE_SIZE) or []
            items = page if isinstance(page, list) else page.get("items") or []
            profiles += items
            if len(items) < PAGE_SIZE:
                break
    if name:
        profiles = [profile for profile in profiles if profile["name"] == name]
    module.exit_json(changed=False, profiles=profiles)


if __name__ == "__main__":
    main()
