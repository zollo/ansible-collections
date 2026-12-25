#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: private_ca_certificate
short_description: Keep a certificate from DigiCert ONE Private CA valid
version_added: 1.0.0
description:
  - Issue a certificate to a file, replace it when it is about to expire, and revoke certificates.
author:
  - Joe Zollo (@zollo)
options:
  issuer_id:
    description:
      - ID of the CA that issues the certificate. Required with O(state=present).
    type: str
  template_id:
    description:
      - ID of the certificate template. Required with O(state=present).
    type: str
  certificate_id:
    description:
      - ID of the certificate to revoke. Required with O(state=revoked), and not used otherwise.
    type: str
  revocation_reason:
    description:
      - Why the certificate is revoked, such as V(key_compromise) or V(superseded).
    type: str
    default: unspecified
  comments:
    description:
      - Note about the revocation.
    type: str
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
  - module: zollo.digicert.private_ca_authority_info
  - module: zollo.digicert.private_ca_template_info
"""

EXAMPLES = r"""
- name: Keep the certificate of an internal service valid
  zollo.digicert.private_ca_certificate:
    api_key: "{{ private_ca_api_key }}"
    issuer_id: "{{ issuing_ca_id }}"
    template_id: "{{ template_id }}"
    csr: "{{ lookup('ansible.builtin.file', 'app.csr') }}"
    common_name: app.internal.example.com
    dns_names: [app.internal.example.com]
    validity_days: 90
    renew_days: 30
    dest: "{{ playbook_dir }}/files/app.pem"
    mode: "0644"
  register: certificate
  delegate_to: localhost

- name: Revoke a certificate
  zollo.digicert.private_ca_certificate:
    api_key: "{{ private_ca_api_key }}"
    state: revoked
    certificate_id: "{{ certificate.certificate_id }}"
    revocation_reason: cessation_of_operation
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
certificate_id:
  description: ID of the certificate, to revoke it later.
  returned: when DigiCert knows the certificate
  type: str
  sample: 1A2B3C4D5E6F1A2B3C4D5E6F1A2B3C4D
"""

import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    ONE_REQUIRED_BY,
    ONE_REQUIRED_ONE_OF,
    private_ca_argument_spec,
    private_ca_client,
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
    from digicert import PrivateCAClient


def is_revoked(certificate: dict[str, t.Any]) -> bool:
    return bool((certificate.get("revocation") or {}).get("revoked"))


def ensure_present(module: AnsibleModule, client: PrivateCAClient) -> dict[str, t.Any]:
    params = module.params

    def look_up(serial_number: str) -> Record | None:
        for certificate in client.certificates.iter(serial_number=serial_number):
            return Record(is_revoked(certificate), {"certificate_id": certificate["id"]})
        return None

    def issue(reason: str, expiring: str | None) -> Issued:
        days = params["validity_days"]
        answer = client.certificates.issue(
            issuer_id=params["issuer_id"],
            template_id=params["template_id"],
            csr=params["csr"],
            validity={"duration_unit": "days", "duration_value": days} if days else None,
            subject=requested_subject(params) or None,
            extensions=requested_extensions(params) or None,
        )
        chain = [ca["blob"] for ca in answer.get("chain") or []] if params["include_chain"] else []
        return Issued([answer.get("blob") or "", *chain], {"certificate_id": answer["id"]})

    return ensure_certificate(module, look_up, issue)


def revoke(module: AnsibleModule, client: PrivateCAClient) -> dict[str, t.Any]:
    params = module.params
    certificate_id = params["certificate_id"]
    if is_revoked(client.certificates.get(certificate_id)):
        return {"changed": False, "certificate_id": certificate_id}
    if not module.check_mode:
        client.certificates.revoke(
            certificate_id, reason=params["revocation_reason"], comments=params["comments"]
        )
    return {
        "changed": True,
        "certificate_id": certificate_id,
        "diff": {"before": {"revoked": False}, "after": {"revoked": True}},
    }


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **private_ca_argument_spec(),
            **certificate_file_argument_spec(),
            "issuer_id": {"type": "str"},
            "template_id": {"type": "str"},
            "certificate_id": {"type": "str"},
            "revocation_reason": {"type": "str", "default": "unspecified"},
            "comments": {"type": "str"},
        },
        add_file_common_args=True,
        required_one_of=ONE_REQUIRED_ONE_OF,
        required_by=ONE_REQUIRED_BY,
        required_if=[
            ("state", "present", (*FILE_REQUIRED, "issuer_id", "template_id")),
            ("state", "revoked", ("certificate_id",)),
        ],
        supports_check_mode=True,
    )
    action = ensure_present if module.params["state"] == "present" else revoke
    with private_ca_client(module) as client:
        result = action(module, client)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
