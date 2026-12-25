#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_domain
short_description: Manage domains in DigiCert CertCentral
version_added: 1.0.0
description:
  - Add domains to the account, submit them for validation, and deactivate or delete them.
  - The module returns the token that proves control of the domain, so that a later task can
    publish it. DigiCert validates the domain after that.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the domain. DigiCert leaves out a leading V(www.), and so does the module.
    type: str
    required: true
  state:
    description:
      - V(present) adds the domain, or activates it when it is inactive.
      - V(inactive) deactivates the domain. Nothing happens when the domain does not exist.
      - V(absent) deletes the domain. DigiCert may ask to validate it again for later orders.
    type: str
    choices: [present, inactive, absent]
    default: present
  organization_id:
    description:
      - ID of the organization the domain belongs to. Required to add a domain.
      - Only used to add a domain.
    type: int
  validations:
    description:
      - Types of validation the domain must be submitted for, such as V(ov) or V(ev).
      - If not set, a new domain is submitted for V(ov) and an existing one is left alone.
      - Types that are not listed are kept.
    type: list
    elements: str
  dcv_method:
    description:
      - How to prove control of the domain, such as V(dns-txt-token), V(dns-cname-token),
        V(http-token) or V(email).
      - If not set, DigiCert uses V(email) for a new domain, and an existing one is left alone.
    type: str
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
  - module: zollo.digicert.certcentral_domain_info
"""

EXAMPLES = r"""
- name: Add a domain that is validated through DNS
  zollo.digicert.certcentral_domain:
    api_key: "{{ certcentral_api_key }}"
    name: example.com
    organization_id: 123456
    dcv_method: dns-txt-token
  register: result

- name: Show the TXT record to publish
  ansible.builtin.debug:
    msg: "{{ result.domain.name }} TXT {{ result.domain.dcv_token.token }}"
  when: result.domain.dcv_token is defined

- name: Delete a domain
  zollo.digicert.certcentral_domain:
    api_key: "{{ certcentral_api_key }}"
    name: example.com
    state: absent
"""

RETURN = r"""
domain:
  description: The domain as DigiCert returns it, with its validations and its DCV token.
  returned: when the domain exists, except in check mode when the task would add it
  type: dict
  sample:
    id: 4321
    name: example.com
    is_active: true
    dcv_method: dns-txt-token
    dcv_token:
      token: fjqr7th5ds
      status: pending
      expiration_date: "2027-01-23T18:00:00+00:00"
    validations:
      - type: ov
        status: pending
"""

import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)
from ansible_collections.zollo.digicert.plugins.module_utils.certcentral import (
    get_domain,
    list_domains,
)

if t.TYPE_CHECKING:
    from digicert import CertCentralClient


def validation_types(domain: dict[str, t.Any]) -> list[str]:
    """Return the validations that are pending or active."""
    return sorted(v["type"] for v in domain.get("validations") or [] if v["status"] != "expired")


def as_diff(domain: dict[str, t.Any]) -> dict[str, t.Any]:
    return {
        "name": domain["name"],
        "is_active": domain["is_active"],
        "dcv_method": domain.get("dcv_method"),
        "validations": validation_types(domain),
    }


def add_domain(module: AnsibleModule, client: CertCentralClient, name: str) -> dict[str, t.Any]:
    params = module.params
    if params["organization_id"] is None:
        module.fail_json(msg=f"Domain {name} does not exist. Set organization_id to add it.")
    body = {
        "name": name,
        "organization": {"id": params["organization_id"]},
        "validations": [{"type": kind} for kind in params["validations"] or ["ov"]],
    }
    if params["dcv_method"]:
        body["dcv_method"] = params["dcv_method"]
    result: dict[str, t.Any] = {"changed": True, "diff": {"before": {}, "after": body}}
    if not module.check_mode:
        result["domain"] = get_domain(client, client.domains.create(body)["id"])
    return result


def update_domain(
    module: AnsibleModule, client: CertCentralClient, domain_id: int
) -> dict[str, t.Any]:
    params = module.params
    domain = get_domain(client, domain_id)
    before = as_diff(domain)
    after = {**before, "is_active": params["state"] == "present"}
    missing: list[str] = []
    if after["is_active"]:
        after["dcv_method"] = params["dcv_method"] or before["dcv_method"]
        missing = sorted(set(params["validations"] or []) - set(before["validations"]))
        after["validations"] = sorted([*before["validations"], *missing])
    if before == after:
        return {"changed": False, "domain": domain}

    if not module.check_mode:
        if not after["is_active"]:
            client.domains.deactivate(domain_id)
        elif not before["is_active"]:
            client.domains.activate(domain_id)
        if after["dcv_method"] != before["dcv_method"]:
            client.domains.change_dcv_method(domain_id, after["dcv_method"])
        if missing:
            client.domains.submit_for_validation(
                domain_id, {"validations": [{"type": kind} for kind in missing]}
            )
        domain = get_domain(client, domain_id)
    return {"changed": True, "domain": domain, "diff": {"before": before, "after": after}}


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **certcentral_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {
                "type": "str",
                "choices": ["present", "inactive", "absent"],
                "default": "present",
            },
            "organization_id": {"type": "int"},
            "validations": {"type": "list", "elements": "str"},
            "dcv_method": {"type": "str"},
        },
        supports_check_mode=True,
    )
    name, state = module.params["name"].lower().removeprefix("www."), module.params["state"]

    with certcentral_client(module) as client:
        found = list_domains(client, name)
        if state == "absent":
            for domain in [] if module.check_mode else found:
                client.domains.delete(domain["id"])
            before = {"name": name} if found else {}
            result = {"changed": bool(found), "diff": {"before": before, "after": {}}}
        elif found:
            result = update_domain(module, client, found[0]["id"])
        elif state == "present":
            result = add_domain(module, client, name)
        else:
            result = {"changed": False}
    module.exit_json(**result)


if __name__ == "__main__":
    main()
