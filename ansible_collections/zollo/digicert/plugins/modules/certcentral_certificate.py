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

import os
import tempfile

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.digicert.plugins.module_utils.auth import (
    certcentral_argument_spec,
    certcentral_client,
)


def write_file(module: AnsibleModule, dest: str, content: bytes) -> bool:
    """Write the file if its content differs, and return whether it did."""
    if os.path.exists(dest):
        with open(dest, "rb") as handle:
            if handle.read() == content:
                return False
    if not module.check_mode:
        descriptor, temporary = tempfile.mkstemp(dir=module.tmpdir)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
        module.atomic_move(temporary, dest, unsafe_writes=module.params["unsafe_writes"])
    return True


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
    if os.path.isdir(dest):
        module.fail_json(msg=f"dest must be a file, but {dest} is a directory.")
    if not os.path.isdir(os.path.dirname(os.path.abspath(dest))):
        module.fail_json(msg=f"The directory of {dest} does not exist.")

    with certcentral_client(module) as client:
        if params["order_id"] is None:
            content = client.certificates.download(params["certificate_id"], params["format"])
        else:
            content = client.certificates.download_by_order(params["order_id"], params["format"])

    changed = write_file(module, dest, content)
    if os.path.exists(dest):
        changed = module.set_fs_attributes_if_different(
            module.load_file_common_arguments(params), changed
        )
    module.exit_json(changed=changed, dest=dest)


if __name__ == "__main__":
    main()
