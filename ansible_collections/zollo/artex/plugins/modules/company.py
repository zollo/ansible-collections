#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: company
short_description: Manage companies in ARTEX
version_added: 1.0.0
description:
  - Create and delete companies, and manage the scope rules that say which assets belong to them.
author:
  - Joe Zollo (@zollo)
options:
  name:
    description:
      - Name of the company. ARTEX ignores case and extra spaces when it compares names.
    type: str
    required: true
  state:
    description:
      - Whether the company exists.
    type: str
    choices: [present, absent]
    default: present
  scope:
    description:
      - Scope rules the company must have. If not set, the scope is left alone.
      - A domain rule must name the registrable domain, such as V(example.com), which covers its
        subdomains. ARTEX accepts a rule for V(shop.example.com), but it matches no asset.
    type: list
    elements: dict
    suboptions:
      kind:
        description:
          - Kind of rule. If not set, ARTEX works it out from the value.
        type: str
        choices: [domain, ip, cidr, icp, keyword]
      value:
        description:
          - The domain, address, network, ICP number or keyword.
        type: str
        required: true
  purge_scope:
    description:
      - Whether to remove the scope rules that are not in O(scope).
    type: bool
    default: false
  reason:
    description:
      - Note stored with the scope rules that the task adds to an existing company.
    type: str
    default: ""
  delete_assets:
    description:
      - Whether to delete the assets of the company with it. Only used with O(state=absent).
    type: bool
    default: false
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
  - module: zollo.artex.company_info
"""

EXAMPLES = r"""
- name: Create a company with its scope
  zollo.artex.company:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme
    scope:
      - kind: domain
        value: acme.example
      - kind: cidr
        value: 192.0.2.0/24

- name: Keep only one scope rule
  zollo.artex.company:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme
    scope:
      - value: acme.example
    purge_scope: true
    reason: Rescoped after the kickoff

- name: Delete a company and its assets
  zollo.artex.company:
    url: https://artex.example.com
    token: "{{ artex_token }}"
    name: Acme
    state: absent
    delete_assets: true
"""

RETURN = r"""
company:
  description: The company as ARTEX returns it, with its scope rules.
  returned: when the company exists, except in check mode when the task would create it
  type: dict
  sample:
    id: 1
    name: Acme
    scope:
      - id: 4
        company_id: 1
        kind: domain
        domain: acme.example
        raw: acme.example
"""

import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.zollo.artex.plugins.module_utils.auth import (
    AUTH_REQUIRED_ONE_OF,
    artex_client,
    auth_argument_spec,
)
from ansible_collections.zollo.artex.plugins.module_utils.company import company_key

if t.TYPE_CHECKING:
    from artex_client import ArtexClient


def find_company(client: ArtexClient, name: str) -> dict[str, t.Any] | None:
    """Return the company with this name, or None."""
    for company in client.companies.list():
        if company_key(company["name"]) == company_key(name):
            return company
    return None


def matches(rule: dict[str, t.Any], wanted: dict[str, t.Any]) -> bool:
    """Return whether a stored rule is the wanted one, as written or as ARTEX normalized it."""
    if wanted["kind"] and wanted["kind"] != rule["kind"]:
        return False
    forms = {(rule.get(key) or "").lower() for key in ("raw", "domain", "net", "value")}
    return wanted["value"].strip().lower() in forms


def rule_text(rule: dict[str, t.Any]) -> str:
    """Return a stored rule in its normalized form, to compare and to show in a diff."""
    value = rule.get("domain") or rule.get("net") or rule.get("value") or rule.get("raw")
    return f"{rule['kind']} {value}"


def wanted_text(wanted: dict[str, t.Any]) -> str:
    """Return a rule that is not stored yet, to show in a diff."""
    return f"{wanted['kind'] or 'auto'} {wanted['value']}"


def as_diff(name: str, rules: list[str]) -> dict[str, t.Any]:
    return {"name": name, "scope": sorted(rules)}


def check_rejected(module: AnsibleModule, count: int, errors: list[str], changed: bool) -> None:
    """Fail when ARTEX stored only some of the rules, which it reports as a success."""
    if count:
        module.fail_json(
            msg=f"ARTEX rejected {count} scope rule(s) and kept the others: {'; '.join(errors)}",
            changed=changed,
        )


def create_company(module: AnsibleModule, client: ArtexClient) -> dict[str, t.Any]:
    name, scope = module.params["name"], module.params["scope"] or []
    result: dict[str, t.Any] = {
        "changed": True,
        "diff": {"before": {}, "after": as_diff(name, [wanted_text(rule) for rule in scope])},
    }
    if module.check_mode:
        return result
    created = client.companies.create(name=name, scope=clean_scope(scope))
    check_rejected(module, created.get("scope_invalid", 0), created.get("scope_errors", []), True)
    result["company"] = find_company(client, name)
    return result


def clean_scope(scope: list[dict[str, t.Any]]) -> list[dict[str, str]]:
    """Leave out the kinds that ARTEX must work out."""
    return [{key: value for key, value in rule.items() if value} for rule in scope]


def update_scope(
    module: AnsibleModule, client: ArtexClient, company: dict[str, t.Any]
) -> dict[str, t.Any]:
    scope, purge = module.params["scope"], module.params["purge_scope"]
    current = company["scope"] or []
    before = [rule_text(rule) for rule in current]
    unchanged = {"changed": False, "company": company}
    if scope is None:
        return unchanged

    missing = [want for want in scope if not any(matches(rule, want) for rule in current)]
    kept = [rule for rule in current if not purge or any(matches(rule, wanted) for wanted in scope)]
    if not missing and len(kept) == len(current):
        return unchanged

    if module.check_mode:
        after = [rule_text(rule) for rule in kept] + [wanted_text(rule) for rule in missing]
        changed = True
    else:
        answer = client.companies.set_scope(
            company["id"],
            clean_scope(scope if purge else missing),
            reason=module.params["reason"],
            reset=purge,
        )
        company = find_company(client, company["name"]) or company
        after = [rule_text(rule) for rule in company["scope"] or []]
        # Two spellings of one rule are the same rule to ARTEX, so compare what it stored.
        changed = sorted(before) != sorted(after)
        check_rejected(module, answer.get("invalid", 0), answer.get("errors", []), changed)

    return {
        "changed": changed,
        "company": company,
        "diff": {
            "before": as_diff(company["name"], before),
            "after": as_diff(company["name"], after),
        },
    }


def delete_company(
    module: AnsibleModule, client: ArtexClient, company: dict[str, t.Any]
) -> dict[str, t.Any]:
    if not module.check_mode:
        client.companies.delete(company["id"], delete_assets=module.params["delete_assets"])
    before = as_diff(company["name"], [rule_text(rule) for rule in company["scope"] or []])
    return {"changed": True, "diff": {"before": before, "after": {}}}


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            **auth_argument_spec(),
            "name": {"type": "str", "required": True},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
            "scope": {
                "type": "list",
                "elements": "dict",
                "options": {
                    "kind": {
                        "type": "str",
                        "choices": ["domain", "ip", "cidr", "icp", "keyword"],
                    },
                    "value": {"type": "str", "required": True},
                },
            },
            "purge_scope": {"type": "bool", "default": False},
            "reason": {"type": "str", "default": ""},
            "delete_assets": {"type": "bool", "default": False},
        },
        required_one_of=AUTH_REQUIRED_ONE_OF,
        supports_check_mode=True,
    )

    with artex_client(module) as client:
        company = find_company(client, module.params["name"])
        if module.params["state"] == "absent":
            result = delete_company(module, client, company) if company else {"changed": False}
        elif company:
            result = update_scope(module, client, company)
        else:
            result = create_company(module, client)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
