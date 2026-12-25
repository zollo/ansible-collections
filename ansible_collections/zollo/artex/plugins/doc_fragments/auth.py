# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations


class ModuleDocFragment:
    """Connection options shared by every zollo.artex module."""

    DOCUMENTATION = r"""
options:
  url:
    description:
      - Address of the ARTEX server, for example V(https://artex.example.com).
      - If not set, the value of the E(ARTEX_URL) environment variable is used.
      - Required, in the task or in the environment.
    type: str
    required: true
  token:
    description:
      - Session token from an earlier login.
      - If not set, the value of the E(ARTEX_TOKEN) environment variable is used.
      - Takes precedence over O(password).
      - One of O(token) and O(password) is required.
    type: str
  username:
    description:
      - User to log in as when O(password) is used.
    type: str
    default: ARTEX
  password:
    description:
      - Password to log in with when O(token) is not set.
      - The module opens a session for the task and closes it at the end.
      - If not set, the value of the E(ARTEX_PASSWORD) environment variable is used.
    type: str
  flavor:
    description:
      - Which ARTEX distribution the server runs.
      - If not set, the value of the E(ARTEX_FLAVOR) environment variable is used.
        Without either, the SDK asks the server when it needs to know.
    type: str
    choices: [official, artex070]
  validate_certs:
    description:
      - Whether to verify the TLS certificate of the server.
    type: bool
    default: true
  ca_path:
    description:
      - Path of a CA bundle to verify the server with, instead of the system store.
      - Ignored when O(validate_certs=false).
    type: path
  timeout:
    description:
      - Seconds to wait for each response.
    type: int
    default: 30
requirements:
  - python >= 3.12
  - artex-client >= 0.4.0, from U(https://github.com/zollo/artex-python/releases)
notes:
  - The C(artex-client) project on PyPI is unrelated. Install the SDK from the
    C(requirements.txt) of this collection.
  - Modules run where the task runs, so the SDK and the environment variables must exist there.
    Use C(delegate_to=localhost) to call the API from the control node.
"""
