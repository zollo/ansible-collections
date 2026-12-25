#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: finding_info
short_description: Get findings from ARTEX
version_added: 1.0.0
description:
  - Get the findings that ARTEX agents recorded, from every task or by filter.
  - Findings can hold secrets that a test uncovered. Use C(no_log) to keep them out of the output.
author:
  - Joe Zollo (@zollo)
options:
  finding_id:
    description:
      - Only return the finding with this ID. ARTEX returns the detailed report only then.
    type: int
  task_id:
    description:
      - Only return the findings of this task.
    type: int
  company_id:
    description:
      - Only return the findings of this company.
    type: int
  severity:
    description:
      - Only return findings of this severity.
    type: str
    choices: [critical, high, medium, low]
  status:
    description:
      - Only return findings with this review status.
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
  verification_status:
    description:
      - Only return findings with this verification status.
    type: str
    choices: [verified, unverified, blocked, not_assessed, false_positive]
extends_documentation_fragment:
  - ansible.builtin.action_common_attributes
  - zollo.artex.auth
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  platform:
    platforms: all
seealso:
  - module: zollo.artex.finding
"""

EXAMPLES = r"""
- name: Get the critical findings of a task
  zollo.artex.finding_info:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    task_id: 3
    severity: critical
  register: result
  no_log: true

- name: Fail when there are any
  ansible.builtin.assert:
    that: result.findings | length == 0
    fail_msg: "The test found {{ result.findings | length }} critical finding(s)."
"""

RETURN = r"""
findings:
  description: The findings as ARTEX returns them. Empty when none matches.
  returned: success
  type: list
  elements: dict
  sample:
    - id: "17"
      name: Authentication bypass on /account
      severity: critical
      status: pending
      verification_status: verified
      task_id: "3"
"""

import contextlib
import typing as t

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

if t.TYPE_CHECKING:
    from artex_client import ArtexClient

PAGE_SIZE = 200  # The most that ARTEX returns at once.


def list_findings(client: ArtexClient, filters: dict[str, t.Any]) -> list[dict[str, t.Any]]:
    """Return the findings of every page."""
    findings: list[dict[str, t.Any]] = []
    page = 1
    while True:
        # The "task" parameter of the API ignores the other filters. "task_id" does not.
        answer = client.findings.list(page=page, limit=PAGE_SIZE, **filters)
        findings += answer["items"]
        if not answer["items"] or len(findings) >= answer["total"]:
            return findings
        page += 1


def main() -> None:
    filters = ("task_id", "company_id", "severity", "status", "verification_status")
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "finding_id": {"type": "int"},
            "task_id": {"type": "int"},
            "company_id": {"type": "int"},
            "severity": {"type": "str", "choices": SEVERITIES},
            "status": {"type": "str", "choices": STATUSES},
            "verification_status": {
                "type": "str",
                "choices": ["verified", "unverified", "blocked", "not_assessed", "false_positive"],
            },
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        mutually_exclusive=[("finding_id", name) for name in filters],
        supports_check_mode=True,
    )
    params = module.params

    with artex_client(module) as client:
        if params["finding_id"] is None:
            query = {name.replace("company_id", "company"): params[name] for name in filters}
            findings = list_findings(client, query)
        else:
            try:
                findings = [client.findings.get(params["finding_id"])]
            except NotFoundError:
                findings = []
    module.exit_json(changed=False, findings=findings)


if __name__ == "__main__":
    main()
