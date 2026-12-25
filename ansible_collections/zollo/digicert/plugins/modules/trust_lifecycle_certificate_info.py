#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: trust_lifecycle_certificate_info
short_description: Get certificates from DigiCert Trust Lifecycle Manager
version_added: 1.0.0
description:
  - Search the certificate inventory. DigiCert returns at most 10000 certificates for a search.
author:
  - Joe Zollo (@zollo)
options:
  common_name:
    description:
      - Only return certificates with this common name.
    type: str
  serial_number:
    description:
      - Only return the certificate with this serial number.
    type: str
  status:
    description:
      - Only return certificates with this status.
    type: str
    choices: [issued, revoked, expired, suspended]
  profile_id:
    description:
      - Only return certificates from this profile.
    type: str
  seat_id:
    description:
      - Only return certificates of this seat.
    type: str
  expires_before:
    description:
      - Only return certificates that expire on this date or earlier, such as V(2027-01-31).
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
- name: Get the certificates that expire within 30 days
  zollo.digicert.trust_lifecycle_certificate_info:
    api_key: "{{ tlm_api_key }}"
    status: issued
    expires_before: "{{ '%Y-%m-%d' | strftime(now().timestamp() + 30 * 86400) }}"
  register: result
"""

RETURN = r"""
certificates:
  description: The certificates as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - common_name: web01.example.com
      serial_number: 0F6F55555658A989F0F463A4DA0D807F
      status: issued
      valid_to: "2027-06-30T23:59:59Z"
      seat:
        seat_id: web01.example.com
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    ONE_REQUIRED_BY,
    ONE_REQUIRED_ONE_OF,
    trust_lifecycle_argument_spec,
    trust_lifecycle_client,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **trust_lifecycle_argument_spec(),
            "common_name": {"type": "str"},
            "serial_number": {"type": "str"},
            "status": {"type": "str", "choices": ["issued", "revoked", "expired", "suspended"]},
            "profile_id": {"type": "str"},
            "seat_id": {"type": "str"},
            "expires_before": {"type": "str"},
        },
        required_one_of=ONE_REQUIRED_ONE_OF,
        required_by=ONE_REQUIRED_BY,
        supports_check_mode=True,
    )
    params = module.params
    names = ("common_name", "serial_number", "status", "profile_id", "seat_id")
    filters = {name: params[name] for name in names}
    if params["expires_before"]:
        filters["valid_to"] = f"_{params['expires_before']}"

    with trust_lifecycle_client(module) as client:
        certificates = list(client.certificates.iter(**filters))
    module.exit_json(changed=False, certificates=certificates)


if __name__ == "__main__":
    main()
