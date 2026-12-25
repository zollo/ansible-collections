#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: trust_lifecycle_certificate
short_description: Keep a certificate from DigiCert Trust Lifecycle Manager valid
version_added: 1.0.0
description:
  - Issue a certificate to a file, renew it when it is about to expire, and revoke certificates.
  - A certificate uses a seat of the account, and one from a public CA can cost money.
author:
  - Joe Zollo (@zollo)
options:
  profile_id:
    description:
      - ID of the certificate profile. Required with O(state=present).
    type: str
  seat_id:
    description:
      - ID of the seat the certificate belongs to, such as the name of the host. Required with
        O(state=present).
    type: str
  request_id:
    description:
      - ID of an earlier request that had to be approved first. The module picks up its certificate
        instead of asking for another one.
    type: str
  tags:
    description:
      - Tags for a new certificate.
    type: list
    elements: str
  serial_number:
    description:
      - Serial number of the certificate to revoke. Required with O(state=revoked), and not used
        otherwise.
    type: str
  revocation_reason:
    description:
      - Why the certificate is revoked. V(certificate_hold) only suspends it.
      - For a public certificate, DigiCert only accepts V(key_compromise), V(affiliation_changed),
        V(superseded) and V(cessation_of_operation).
    type: str
    choices:
      - unspecified
      - key_compromise
      - affiliation_changed
      - superseded
      - cessation_of_operation
      - privilege_withdrawn
      - certificate_hold
    default: unspecified
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - ansible.builtin.files
  - zollo.digicert.auth
  - zollo.digicert.auth.one
  - zollo.digicert.certificate_file
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
  platform:
    platforms: posix
seealso:
  - module: zollo.digicert.trust_lifecycle_certificate_info
  - module: zollo.digicert.trust_lifecycle_profile_info
"""

EXAMPLES = r"""
- name: Keep the certificate of a web server valid
  zollo.digicert.trust_lifecycle_certificate:
    api_key: "{{ tlm_api_key }}"
    profile_id: "{{ profile_id }}"
    seat_id: web01.example.com
    csr: "{{ lookup('ansible.builtin.file', 'web01.csr') }}"
    common_name: web01.example.com
    dns_names: [web01.example.com]
    renew_days: 30
    dest: "{{ playbook_dir }}/files/web01.pem"
    mode: "0644"
  register: certificate
  delegate_to: localhost

- name: Revoke a certificate
  zollo.digicert.trust_lifecycle_certificate:
    api_key: "{{ tlm_api_key }}"
    state: revoked
    serial_number: "{{ certificate.serial_number }}"
    revocation_reason: superseded
"""

RETURN = r"""
dest:
  description: Path of the file.
  returned: with O(state=present)
  type: str
  sample: /etc/ssl/certs/app.pem
reason:
  description:
    - Why the task replaced the certificate, or would in check mode. V(null) when it did not.
  returned: with O(state=present)
  type: str
  choices: [missing, unreadable, key, names, revoked, expiring]
  sample: expiring
serial_number:
  description: Serial number of the certificate in the file.
  returned: with O(state=present), except in check mode when the certificate would be replaced
  type: str
  sample: 0F6F55555658A989F0F463A4DA0D807F
valid_to:
  description: When the certificate expires.
  returned: with O(state=present), except in check mode when the certificate would be replaced
  type: str
  sample: "2027-06-30T23:59:59+00:00"
request_id:
  description:
    - ID of the request when DigiCert does not issue the certificate at once. The task fails then.
      Set O(request_id) to this value once the request is approved.
  returned: when the certificate must be approved
  type: str
  sample: a8dc55ac-39a2-4c01-95ff-9108f33ff965
"""

import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    ONE_REQUIRED_BY,
    ONE_REQUIRED_ONE_OF,
    trust_lifecycle_argument_spec,
    trust_lifecycle_client,
)
from ansible_collections.zollo.digicert.plugins.module_utils.certificate_file import (
    FILE_REQUIRED,
    Issued,
    Record,
    certificate_file_argument_spec,
    ensure_certificate,
    requested_extensions,
    requested_subject,
)

if t.TYPE_CHECKING:
    from digicert import TrustLifecycleClient

REASONS = [
    "unspecified",
    "key_compromise",
    "affiliation_changed",
    "superseded",
    "cessation_of_operation",
    "privilege_withdrawn",
    "certificate_hold",
]


def ensure_present(module: AnsibleModule, client: TrustLifecycleClient) -> dict[str, t.Any]:
    params = module.params

    def look_up(serial_number: str) -> Record | None:
        for certificate in client.certificates.iter(serial_number=serial_number):
            return Record(certificate["status"] in ("revoked", "suspended"), {})
        return None

    def issue(reason: str, expiring: str | None) -> Issued:
        body: dict[str, t.Any] = {
            "csr": params["csr"],
            "delivery_format": "x509",
            "include_ca_chain": params["include_chain"],
        }
        if params["validity_days"]:
            body["validity"] = {"unit": "days", "duration": params["validity_days"]}
        if params["request_id"]:
            answer = client.certificates.pickup(params["request_id"])
        elif expiring:
            answer = client.certificates.renew(expiring, body)
        else:
            body["profile"] = {"id": params["profile_id"]}
            body["seat"] = {"seat_id": params["seat_id"]}
            body["tags"] = params["tags"]
            body["attributes"] = {
                "subject": requested_subject(params),
                "extensions": requested_extensions(params),
            }
            answer = client.certificates.issue(
                {key: value for key, value in body.items() if value is not None}
            )
        if not answer.get("certificate"):
            request_id = answer.get("request_id") or params["request_id"]
            module.fail_json(
                msg="DigiCert has not issued the certificate yet. Once the request is approved, "
                f"run the task again with request_id={request_id}. Without it, the task asks for "
                "another certificate.",
                changed=not params["request_id"],
                request_id=request_id,
            )
        return Issued([answer["certificate"]], {})

    return ensure_certificate(module, look_up, issue)


def revoke(module: AnsibleModule, client: TrustLifecycleClient) -> dict[str, t.Any]:
    params = module.params
    serial_number, reason = params["serial_number"], params["revocation_reason"]
    found = list(client.certificates.iter(serial_number=serial_number, max_items=1))
    if not found:
        module.fail_json(msg=f"There is no certificate with the serial number {serial_number}.")
    status = found[0]["status"]
    target = "suspended" if reason == "certificate_hold" else "revoked"
    result = {"changed": False, "serial_number": serial_number}
    if status in ("revoked", "expired", target):
        return result
    if not module.check_mode:
        client.certificates.revoke(serial_number, reason)
    return {
        **result,
        "changed": True,
        "diff": {"before": {"status": status}, "after": {"status": target}},
    }


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **trust_lifecycle_argument_spec(),
            **certificate_file_argument_spec(),
            "profile_id": {"type": "str"},
            "seat_id": {"type": "str"},
            "request_id": {"type": "str"},
            "tags": {"type": "list", "elements": "str"},
            "serial_number": {"type": "str"},
            "revocation_reason": {"type": "str", "choices": REASONS, "default": "unspecified"},
        },
        add_file_common_args=True,
        required_one_of=ONE_REQUIRED_ONE_OF,
        required_by=ONE_REQUIRED_BY,
        required_if=[
            ("state", "present", (*FILE_REQUIRED, "profile_id", "seat_id")),
            ("state", "revoked", ("serial_number",)),
        ],
        supports_check_mode=True,
    )
    action = ensure_present if module.params["state"] == "present" else revoke
    with trust_lifecycle_client(module) as client:
        result = action(module, client)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
