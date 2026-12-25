# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations


class ModuleDocFragment:
    """Connection options shared by the zollo.digicert modules, by product."""

    # Every module: zollo.digicert.auth
    DOCUMENTATION = r"""
options:
  base_url:
    description:
      - Root of the API, to use another host than the default of the product.
      - If not set, the environment variable of the product is used, which is
        E(DIGICERT_CERTCENTRAL_BASE_URL), E(DIGICERT_PRIVATE_CA_BASE_URL) or
        E(DIGICERT_TLM_BASE_URL).
    type: str
  timeout:
    description:
      - Seconds to wait for each response.
    type: int
    default: 30
  max_retries:
    description:
      - How often to retry after a rate limit, a network error or, for idempotent requests,
        a server error.
    type: int
    default: 2
requirements:
  - python >= 3.12
  - digicert-python >= 0.1.0, from U(https://github.com/zollo/digicert-python/releases)
notes:
  - Modules run where the task runs, so the SDK and the environment variables must exist there.
    Use C(delegate_to=localhost) to call the API from the control node.
"""

    # CertCentral modules: also zollo.digicert.auth.certcentral
    CERTCENTRAL = r"""
options:
  api_key:
    description:
      - CertCentral API key.
      - If not set, the value of the E(DIGICERT_CERTCENTRAL_API_KEY) or E(DIGICERT_API_KEY)
        environment variable is used.
      - Required, in the task or in the environment.
    type: str
    required: true
  region:
    description:
      - CertCentral platform that holds the account. Ignored when O(base_url) is set.
    type: str
    choices: [us, eu]
    default: us
"""

    # Private CA and Trust Lifecycle Manager modules: also zollo.digicert.auth.one
    ONE = r"""
options:
  api_key:
    description:
      - DigiCert ONE API key.
      - If not set, the environment variable of the product is used, which is
        E(DIGICERT_PRIVATE_CA_API_KEY) or E(DIGICERT_TLM_API_KEY), and then E(DIGICERT_API_KEY).
      - One of O(api_key) and O(client_cert) is required.
    type: str
  client_cert:
    description:
      - Path of a PEM client certificate to authenticate with.
      - Needs a C(clientauth) host in O(base_url).
    type: path
  client_key:
    description:
      - Path of the private key of O(client_cert), if the certificate file does not hold it.
    type: path
  validate_certs:
    description:
      - Whether to verify the TLS certificate of the server.
    type: bool
    default: true
  ca_path:
    description:
      - Path of a CA bundle to verify the server with, instead of the default one.
      - Ignored when O(validate_certs=false).
    type: path
"""
