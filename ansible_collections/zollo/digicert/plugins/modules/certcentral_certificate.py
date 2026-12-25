#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: certcentral_certificate
short_description: Download a certificate from DigiCert CertCentral
version_added: 1.0.0
description:
  - Download an issued certificate to a file. The file only changes when the certificate does.
author:
  - Joe Zollo (@zollo)
options:
  certificate_id:
    description:
      - ID of the certificate to download.
      - Exactly one of O(certificate_id) and O(order_id) is required.
    type: int
  order_id:
    description:
      - ID of the order whose certificate to download.
    type: int
  dest:
    description:
      - Path of the file to write. Its directory must exist.
    type: path
    required: true
  format:
    description:
      - V(pem_all) holds the certificate, the intermediate and the root in PEM format.
      - V(pem_noroot) leaves out the root. Most web servers want this one.
      - V(pem_nointermediate) only holds the certificate.
      - V(p7b) and V(cer) hold a PKCS#7 bundle.
      - The module does not offer the ZIP formats of DigiCert.
    type: str
    choices: [pem_all, pem_noroot, pem_nointermediate, p7b, cer]
    default: pem_noroot
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - ansible.builtin.files
  - zollo.digicert.auth
  - zollo.digicert.auth.certcentral
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  platform:
    platforms: posix
seealso:
  - module: zollo.digicert.certcentral_order
"""

EXAMPLES = r"""
- name: Download the certificate of an order to the control node
  zollo.digicert.certcentral_certificate:
    api_key: "{{ certcentral_api_key }}"
    order_id: 1234567
    dest: "{{ playbook_dir }}/files/www.example.com.pem"
    mode: "0644"
  delegate_to: localhost
  run_once: true

- name: Install it on the web servers
  ansible.builtin.copy:
    src: www.example.com.pem
    dest: /etc/ssl/certs/www.example.com.pem
    owner: root
    group: root
    mode: "0644"
"""

RETURN = r"""
dest:
  description: Path of the file.
  returned: success
  type: str
  sample: /etc/ssl/certs/www.example.com.pem
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)
from ansible_collections.zollo.digicert.plugins.module_utils.certificate_file import (
    apply_attributes,
    check_destination,
    write_file,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **certcentral_argument_spec(),
            "certificate_id": {"type": "int"},
            "order_id": {"type": "int"},
            "dest": {"type": "path", "required": True},
            "format": {
                "type": "str",
                "choices": ["pem_all", "pem_noroot", "pem_nointermediate", "p7b", "cer"],
                "default": "pem_noroot",
            },
        },
        add_file_common_args=True,
        mutually_exclusive=[("certificate_id", "order_id")],
        required_one_of=[("certificate_id", "order_id")],
        supports_check_mode=True,
    )
    params = module.params
    dest = params["dest"]
    check_destination(module, dest)

    with certcentral_client(module) as client:
        if params["order_id"] is None:
            content = client.certificates.download(params["certificate_id"], params["format"])
        else:
            content = client.certificates.download_by_order(params["order_id"], params["format"])

    changed = apply_attributes(module, dest, write_file(module, dest, content))
    module.exit_json(changed=changed, dest=dest)


if __name__ == "__main__":
    main()
