#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_order
short_description: Order, cancel and revoke TLS certificates in DigiCert CertCentral
version_added: 1.0.0
description:
  - Order a TLS certificate, unless the account already has an active order for it.
  - An order can cost money. Run the module in check mode first to see whether it would place one.
  - With O(renew_days), replace a certificate that is about to expire.
author:
  - Joe Zollo (@zollo)
options:
  state:
    description:
      - V(present) orders a certificate if no active order matches.
      - V(canceled) cancels the order O(order_id), which must not be issued yet.
      - V(revoked) asks DigiCert to revoke every certificate of the order O(order_id). This cannot
        be undone. An administrator must approve the request, unless O(skip_approval=true).
      - V(canceled) and V(revoked) do nothing when the order has already ended.
    type: str
    choices: [present, canceled, revoked]
    default: present
  order_id:
    description:
      - ID of the order to cancel or revoke. Not used with O(state=present).
    type: int
  alternative_order_id:
    description:
      - Your own ID for the order, at most 64 characters.
      - If set, an active order matches when it has this ID, and nothing else is compared.
      - A renewal gets the same ID. DigiCert rejects it if the account requires unique IDs.
    type: str
  product_name_id:
    description:
      - Product to order, such as V(ssl_basic) or V(ssl_dv_geotrust_flex).
      - Required with O(state=present).
    type: str
  common_name:
    description:
      - Common name of the certificate. Required with O(state=present).
      - Without O(alternative_order_id), an active order matches when it has the same product and
        common name and covers every name in O(dns_names).
    type: str
  dns_names:
    description:
      - Other names the certificate must cover.
    type: list
    elements: str
    default: []
  csr:
    description:
      - Certificate signing request in PEM format. Required to place an order.
    type: str
  signature_hash:
    description:
      - Hash algorithm of the signature.
    type: str
    default: sha256
  validity_years:
    description:
      - Years the order is valid. This or O(validity_days) is required to place an order.
    type: int
  validity_days:
    description:
      - Days the order is valid.
    type: int
  renew_days:
    description:
      - Replace the certificate when it expires within this many days. If not set, the module never
        replaces one.
      - While the order stays valid for longer than that, DigiCert reissues the certificate, which
        is part of the order. After that the module places a renewal order, which can cost money.
      - O(csr) is required then, and a new order also needs the options of the first one.
    type: int
  organization_id:
    description:
      - ID of the organization. DigiCert requires it for OV and EV products.
    type: int
  technical_contact:
    description:
      - Contact for the order. DigiCert requires it for DV products.
    type: dict
    suboptions:
      first_name:
        description: First name.
        type: str
        required: true
      last_name:
        description: Last name.
        type: str
        required: true
      email:
        description: Email address.
        type: str
        required: true
      telephone:
        description: Telephone number.
        type: str
        required: true
  container_id:
    description:
      - ID of the container to place the order in.
    type: int
  dcv_method:
    description:
      - How to prove control of the domains, such as V(dns-txt-token) or V(email).
      - DigiCert uses V(email) if not set.
    type: str
  payment_method:
    description:
      - How to pay for the order. DigiCert uses V(balance) if not set.
    type: str
    choices: [balance, profile]
  comments:
    description:
      - Note for the person who approves the order or the revocation, or the reason to cancel.
    type: str
  skip_approval:
    description:
      - Whether to order or revoke without approval. The API key must have the permission to do so.
    type: bool
    default: false
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.digicert.auth
  - zollo.digicert.auth.certcentral
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
  platform:
    platforms: all
seealso:
  - module: zollo.digicert.certcentral_order_info
  - module: zollo.digicert.certcentral_certificate
"""

EXAMPLES = r"""
- name: Order an OV certificate
  zollo.digicert.certcentral_order:
    api_key: "{{ certcentral_api_key }}"
    product_name_id: ssl_basic
    common_name: www.example.com
    dns_names: [example.com]
    csr: "{{ lookup('ansible.builtin.file', 'www.example.com.csr') }}"
    organization_id: 123456
    validity_years: 1
    dcv_method: dns-txt-token
  register: result

- name: Keep a certificate valid, and replace it 30 days before it expires
  zollo.digicert.certcentral_order:
    api_key: "{{ certcentral_api_key }}"
    product_name_id: ssl_basic
    common_name: www.example.com
    csr: "{{ lookup('ansible.builtin.file', 'www.example.com.csr') }}"
    organization_id: 123456
    validity_years: 1
    renew_days: 30

- name: Cancel an order that is not issued yet
  zollo.digicert.certcentral_order:
    api_key: "{{ certcentral_api_key }}"
    order_id: "{{ result.order.id }}"
    state: canceled
    comments: Ordered by mistake

- name: Revoke the certificates of an order
  zollo.digicert.certcentral_order:
    api_key: "{{ certcentral_api_key }}"
    order_id: 1234567
    state: revoked
    comments: The server was retired
"""

RETURN = r"""
order:
  description: The order as DigiCert returns it.
  returned: when the order exists, except in check mode when the task would place one
  type: dict
  sample:
    id: 1234567
    status: issued
    certificate:
      id: 7654321
      common_name: www.example.com
      dns_names: [www.example.com, example.com]
      valid_till: "2027-06-30"
    product:
      name_id: ssl_basic
action:
  description: What the task did, or would do in check mode.
  returned: with O(state=present)
  type: str
  choices: [none, order, reissue, renew]
  sample: reissue
submission:
  description:
    - Answer of DigiCert to the new order or the reissue.
    - It holds the DCV token when O(dcv_method) uses one, and the certificate chain when DigiCert
      issued the certificate at once.
  returned: when the task placed an order or asked for a reissue
  type: dict
  sample:
    id: 1234567
    requests:
      - id: 198
        status: approved
    dcv_random_value: fjqr7th5ds
"""

import contextlib
import datetime
import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)

# certcentral_client() reports a missing SDK.
with contextlib.suppress(ImportError):
    from digicert import NotFoundError

if t.TYPE_CHECKING:
    from digicert import CertCentralClient

ENDED = ("canceled", "rejected", "revoked", "expired")
ISSUED = ("issued", "reissue_pending")


def find_active_order(module: AnsibleModule, client: CertCentralClient) -> int | None:
    """Return the ID of the newest order that makes another one unnecessary, or None."""
    params = module.params
    if params["alternative_order_id"]:
        try:
            answer = client.orders.get_by_alternative_id(params["alternative_order_id"])
        except NotFoundError:
            return None
        active = [o["order_id"] for o in answer["orders"] or [] if o["status"] not in ENDED]
        return max(active, default=None)

    common_name = params["common_name"].lower()
    wanted = {name.lower() for name in params["dns_names"]}
    active = []
    for order in client.orders.iter(filters={"common_name": params["common_name"]}):
        certificate = order["certificate"]
        names = {name.lower() for name in certificate.get("dns_names") or []} | {common_name}
        if (
            order["status"] not in ENDED
            and order["product"]["name_id"] == params["product_name_id"]
            and certificate["common_name"].lower() == common_name
            # DigiCert can add names, so more names than the wanted ones are fine.
            and wanted <= names
        ):
            active.append(order["id"])
    # A renewal is newer than the order it replaces, which stays active until it expires.
    return max(active, default=None)


def has_open_request(order: dict[str, t.Any], kind: str) -> bool:
    """Return whether a request of this kind waits for approval."""
    return any(
        request["type"] == kind and request["status"] in ("submitted", "pending")
        for request in order.get("requests") or []
    )


def next_action(order: dict[str, t.Any], renew_days: int | None) -> str:
    """Return what an active order needs: ``none``, ``reissue`` or ``renew``."""
    days = (order.get("certificate") or {}).get("days_remaining")
    if (
        renew_days is None
        or order["status"] != "issued"
        or days is None
        or days > renew_days
        or has_open_request(order, "reissue")
    ):
        return "none"
    end = order.get("order_valid_till")
    if end:
        today = datetime.datetime.now(datetime.UTC).date()
        if (datetime.date.fromisoformat(end) - today).days > renew_days:
            return "reissue"
    return "renew"


def reissue_body(params: dict[str, t.Any]) -> dict[str, t.Any]:
    """Return the request that reissues the certificate."""
    certificate = {key: params[key] for key in ("common_name", "csr", "signature_hash")}
    if params["dns_names"]:
        certificate["dns_names"] = params["dns_names"]
    body = {
        "certificate": certificate,
        "comments": params["comments"],
        "skip_approval": params["skip_approval"] or None,
    }
    return {key: value for key, value in body.items() if value is not None}


def order_body(params: dict[str, t.Any]) -> dict[str, t.Any]:
    """Return the request that places the order."""
    validity = {"years": params["validity_years"], "days": params["validity_days"]}
    body = {
        **reissue_body(params),
        "order_validity": {unit: value for unit, value in validity.items() if value is not None},
    }
    for name in ("organization", "container"):
        if params[f"{name}_id"] is not None:
            body[name] = {"id": params[f"{name}_id"]}
    for name in ("alternative_order_id", "dcv_method", "payment_method", "technical_contact"):
        body[name] = params[name]
    return {key: value for key, value in body.items() if value is not None}


def ensure_present(module: AnsibleModule, client: CertCentralClient) -> dict[str, t.Any]:
    params = module.params
    order_id = find_active_order(module, client)
    order = client.orders.get(order_id) if order_id is not None else None
    action = next_action(order, params["renew_days"]) if order else "order"
    if action == "none":
        return {"changed": False, "action": action, "order": order}

    why = f"Order {order_id} is about to expire" if order else "No active order matches"
    if not params["csr"]:
        module.fail_json(msg=f"{why}. Set csr to {action} the certificate.")
    if action == "reissue":
        body = reissue_body(params)
    else:
        if params["validity_years"] is None and params["validity_days"] is None:
            module.fail_json(msg=f"{why}. Set validity_years or validity_days to place an order.")
        body = order_body(params)
        if order:
            body["renewal_of_order_id"] = order_id

    before = {}
    if order:
        before = {"order": order_id, "days_remaining": order["certificate"]["days_remaining"]}
    result: dict[str, t.Any] = {
        "changed": True,
        "action": action,
        "diff": {"before": before, "after": body},
    }
    if module.check_mode:
        return {**result, "order": order} if order else result
    if action == "reissue":
        result["submission"] = client.orders.reissue(order_id, body)
    else:
        result["submission"] = client.orders.create(params["product_name_id"], body)
        order_id = result["submission"]["id"]
    result["order"] = client.orders.get(order_id)
    return result


def end_order(module: AnsibleModule, client: CertCentralClient) -> dict[str, t.Any]:
    """Cancel or revoke an order."""
    params = module.params
    order_id, state = params["order_id"], params["state"]
    order = client.orders.get(order_id)
    status = order["status"]
    if status in ENDED or (state == "revoked" and has_open_request(order, "revoke")):
        return {"changed": False, "order": order}
    if state == "canceled" and status in ISSUED:
        module.fail_json(msg=f"Order {order_id} is issued. Use state=revoked to end it.")
    if state == "revoked" and status not in ISSUED:
        module.fail_json(msg=f"Order {order_id} is not issued yet. Use state=canceled to end it.")

    if not module.check_mode:
        if state == "canceled":
            # DigiCert requires a note.
            client.orders.update_status(
                order_id, "canceled", note=params["comments"] or "Canceled with Ansible"
            )
        else:
            client.orders.revoke(
                order_id, comments=params["comments"], skip_approval=params["skip_approval"]
            )
        order = client.orders.get(order_id)
    return {
        "changed": True,
        "order": order,
        "diff": {"before": {"status": status}, "after": {"status": state}},
    }


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **certcentral_argument_spec(),
            "state": {
                "type": "str",
                "choices": ["present", "canceled", "revoked"],
                "default": "present",
            },
            "order_id": {"type": "int"},
            "alternative_order_id": {"type": "str"},
            "product_name_id": {"type": "str"},
            "common_name": {"type": "str"},
            "dns_names": {"type": "list", "elements": "str", "default": []},
            "csr": {"type": "str"},
            "signature_hash": {"type": "str", "default": "sha256"},
            "validity_years": {"type": "int"},
            "validity_days": {"type": "int"},
            "renew_days": {"type": "int"},
            "organization_id": {"type": "int"},
            "technical_contact": {
                "type": "dict",
                "options": {
                    "first_name": {"type": "str", "required": True},
                    "last_name": {"type": "str", "required": True},
                    "email": {"type": "str", "required": True},
                    "telephone": {"type": "str", "required": True},
                },
            },
            "container_id": {"type": "int"},
            "dcv_method": {"type": "str"},
            "payment_method": {"type": "str", "choices": ["balance", "profile"]},
            "comments": {"type": "str"},
            "skip_approval": {"type": "bool", "default": False},
        },
        required_if=[
            ("state", "present", ("product_name_id", "common_name")),
            ("state", "canceled", ("order_id",)),
            ("state", "revoked", ("order_id",)),
        ],
        mutually_exclusive=[("validity_years", "validity_days")],
        supports_check_mode=True,
    )

    with certcentral_client(module) as client:
        if module.params["state"] == "present":
            result = ensure_present(module, client)
        else:
            result = end_order(module, client)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
