# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations


class ModuleDocFragment:
    """Options of the modules that keep a certificate file valid."""

    DOCUMENTATION = r"""
options:
  state:
    description:
      - V(present) makes sure that O(dest) holds a valid certificate for O(csr).
      - V(revoked) revokes a certificate. The file stays as it is.
    type: str
    choices: [present, revoked]
    default: present
  dest:
    description:
      - Path of the certificate file. Its directory must exist.
      - The module asks for a new certificate when the file is missing or unreadable, when the
        certificate is revoked or expires within O(renew_days), when it does not belong to the key
        of O(csr), or when it lacks a requested name.
      - Keep the file. Without it, the module asks for another certificate.
      - Required with O(state=present).
    type: path
  csr:
    description:
      - Certificate signing request in PEM format. Required with O(state=present).
    type: str
  common_name:
    description:
      - Common name of the certificate. If not set, DigiCert decides, usually from O(csr).
    type: str
  dns_names:
    description:
      - DNS names the certificate must hold.
    type: list
    elements: str
    default: []
  ip_addresses:
    description:
      - IP addresses the certificate must hold.
    type: list
    elements: str
    default: []
  subject:
    description:
      - More fields of the subject, by the names the API uses, such as C(organization_name).
      - Only used to ask for a certificate. A difference does not replace one.
    type: dict
    default: {}
  validity_days:
    description:
      - Days the certificate is valid. If not set, DigiCert decides.
    type: int
  renew_days:
    description:
      - Replace the certificate when it expires within this many days.
      - Must be less than O(validity_days).
    type: int
    default: 10
  include_chain:
    description:
      - Whether to write the certificates of the issuing CAs after the certificate.
    type: bool
    default: true
requirements:
  - cryptography >= 42
"""
