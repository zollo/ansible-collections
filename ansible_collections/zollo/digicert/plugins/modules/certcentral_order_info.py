#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_order_info
short_description: Get certificate orders from DigiCert CertCentral
version_added: 1.0.0
description:
  - Get one order with all its details, or a summary of the orders that match a filter.
author:
  - Joe Zollo (@zollo)
options:
  order_id:
    description:
      - Only return the order with this ID, with all its details.
    type: int
  common_name:
    description:
      - Only return orders for this common name.
    type: str
  status:
    description:
      - Only return orders with this status.
    type: str
    choices: [pending, issued, rejected, revoked, waiting_pickup, reissue_pending, canceled]
  product_name_id:
    description:
      - Only return orders for this product, such as V(ssl_basic).
    type: str
  organization_id:
    description:
      - Only return orders for this organization.
    type: int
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
  - module: zollo.digicert.certcentral_order
"""

EXAMPLES = r"""
- name: Get the issued orders
  zollo.digicert.certcentral_order_info:
    api_key: "{{ certcentral_api_key }}"
    status: issued
  register: result

- name: Show the certificates that expire within 30 days
  ansible.builtin.debug:
    msg: >-
      {{ result.orders | map(attribute='certificate')
      | selectattr('days_remaining', 'defined') | selectattr('days_remaining', 'lt', 30)
      | map(attribute='common_name') }}
"""

RETURN = r"""
orders:
  description: The orders as DigiCert returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: 1234567
      status: issued
      certificate:
        id: 7654321
        common_name: www.example.com
        dns_names: [www.example.com, example.com]
        valid_till: "2027-06-30"
        days_remaining: 188
      product:
        name_id: ssl_basic
"""

import contextlib

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)

# certcentral_client() reports a missing SDK.
with contextlib.suppress(ImportError):
    from digicert import NotFoundError

FILTERS = ("common_name", "status", "product_name_id", "organization_id")


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **certcentral_argument_spec(),
            "order_id": {"type": "int"},
            "common_name": {"type": "str"},
            "status": {
                "type": "str",
                "choices": [
                    "pending",
                    "issued",
                    "rejected",
                    "revoked",
                    "waiting_pickup",
                    "reissue_pending",
                    "canceled",
                ],
            },
            "product_name_id": {"type": "str"},
            "organization_id": {"type": "int"},
        },
        mutually_exclusive=[("order_id", name) for name in FILTERS],
        supports_check_mode=True,
    )
    params = module.params

    with certcentral_client(module) as client:
        if params["order_id"] is None:
            orders = list(client.orders.iter(filters={name: params[name] for name in FILTERS}))
        else:
            try:
                orders = [client.orders.get(params["order_id"])]
            except NotFoundError:
                orders = []
    module.exit_json(changed=False, orders=orders)


if __name__ == "__main__":
    main()
