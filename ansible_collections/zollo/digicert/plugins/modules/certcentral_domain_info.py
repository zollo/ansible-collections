#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_domain_info
short_description: Get domains from DigiCert CertCentral
version_added: 1.0.0
description:
  - Get the domains of the account, active and inactive.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Only return the domain with this name, with its validations and its DCV token.
    type: str
  status:
    description:
      - Only return domains with this status.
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
seealso:
  - module: zollo.digicert.certcentral_domain
"""

EXAMPLES = r"""
- name: Get every active domain
  zollo.digicert.certcentral_domain_info:
    api_key: "{{ certcentral_api_key }}"
    status: active
  register: result

- name: Wait until DigiCert has validated a domain
  zollo.digicert.certcentral_domain_info:
    api_key: "{{ certcentral_api_key }}"
    name: example.com
  register: result
  until: "'complete' in result.domains[0].validations | map(attribute='dcv_status')"
  retries: 60
  delay: 60
"""

RETURN = r"""
domains:
  description: The domains as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 4321
      name: example.com
      is_active: true
      dcv_method: dns-txt-token
      validations:
        - type: ov
          status: active
          dcv_status: complete
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)
from ansible_collections.zollo.digicert.plugins.module_utils.certcentral import (
    get_domain,
    list_domains,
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

    with certcentral_client(module) as client:
        domains = list_domains(client, name, module.params["status"])
        if name:
            domains = [get_domain(client, domain["id"]) for domain in domains]
    module.exit_json(changed=False, domains=domains)


if __name__ == "__main__":
    main()
