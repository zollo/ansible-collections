#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: finding
short_description: Review findings in ARTEX
version_added: 1.0.0
description:
  - Change or delete a finding. ARTEX agents record the findings, so the module cannot create one.
author:
  - Joe Zollo (@zollo)
options:
  finding_id:
    description:
      - ID of the finding.
    type: int
    required: true
  state:
    description:
      - Whether the finding exists. V(present) fails when it does not.
    type: str
    choices: [present, absent]
    default: present
  status:
    description:
      - Result of the review.
    type: str
    choices:
      - pending
      - in_progress
      - confirmed
      - resolved
      - fixed
      - false_positive
      - ignored
      - duplicate
      - risk_accepted
  report_state:
    description:
      - How far the finding is in the reporting process.
    type: str
    choices: [none, submitted, accepted, rejected, duplicate]
  severity:
    description:
      - Severity of the finding.
    type: str
    choices: [critical, high, medium, low]
  name:
    description:
      - Title of the finding.
    type: str
  vulnclass:
    description:
      - Vulnerability class of the finding.
    type: str
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.artex.auth
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
  platform:
    platforms: all
seealso:
  - module: zollo.artex.finding_info
"""

EXAMPLES = r"""
- name: Confirm a finding and raise its severity
  zollo.artex.finding:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    finding_id: 17
    status: confirmed
    severity: high

- name: Delete a finding
  zollo.artex.finding:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    finding_id: 17
    state: absent
"""

RETURN = r"""
finding:
  description: The finding as ARTEX returns it, with its evidence and report.
  returned: when the finding exists
  type: dict
  sample:
    id: "17"
    name: Authentication bypass on /account
    severity: high
    status: confirmed
    report_state: none
    task_id: "3"
"""

import contextlib

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.finding import SEVERITIES, STATUSES

# artex_client() reports a missing SDK.
with contextlib.suppress(ImportError):
    from artex_client import NotFoundError

FIELDS = ("status", "report_state", "severity", "name", "vulnclass")


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "finding_id": {"type": "int", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "status": {"type": "str", "choices": STATUSES},
            "report_state": {
                "type": "str",
                "choices": ["none", "submitted", "accepted", "rejected", "duplicate"],
            },
            "severity": {"type": "str", "choices": SEVERITIES},
            "name": {"type": "str"},
            "vulnclass": {"type": "str"},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )
    params = module.params
    finding_id = params["finding_id"]

    with artex_client(module) as client:
        try:
            finding = client.findings.get(finding_id)
        except NotFoundError:
            if params["state"] == "present":
                module.fail_json(msg=f"Finding {finding_id} does not exist.")
            module.exit_json(changed=False)

        before = {key: finding.get(key, "") for key in FIELDS}
        if params["state"] == "absent":
            if not module.check_mode:
                client.findings.delete(finding_id)
            module.exit_json(changed=True, diff={"before": before, "after": {}})

        wanted = {key: params[key].strip() for key in FIELDS if params[key] is not None}
        fields = {key: value for key, value in wanted.items() if before[key] != value}
        if fields and not module.check_mode:
            finding = client.findings.update(finding_id, fields)
    module.exit_json(
        changed=bool(fields),
        finding=finding,
        diff={"before": before, "after": {**before, **fields}},
    )


if __name__ == "__main__":
    main()
