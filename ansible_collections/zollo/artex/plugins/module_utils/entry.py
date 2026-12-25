# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Helpers for the modules that manage an entry with a name or a similar identity."""

from __future__ import annotations

import contextlib
import ipaddress
import typing as t

if t.TYPE_CHECKING:
    from ansible.module_utils.basic import AnsibleModule
    from artex_client import Collection


ASSET_RULE_KINDS = [
    "exact_domain",
    "domain_suffix",
    "fuzzy_domain",
    "exact_ip",
    "fuzzy_ip",
    "cidr",
    "exact_url",
    "fuzzy_url",
]


def name_key(name: str) -> str:
    """Return a name as ARTEX compares it where it ignores case and extra spaces."""
    return " ".join(name.lower().split())


def normalize_pattern(kind: str, pattern: str) -> str:
    """Return the pattern of an asset rule as ARTEX stores it, so that both can be compared."""
    pattern = pattern.strip()
    if kind in ("exact_domain", "domain_suffix", "fuzzy_domain"):
        return pattern.lower().rstrip(".")
    if kind == "fuzzy_ip":
        return pattern.lower()
    # ARTEX rejects a bad address with a better message than this could give.
    with contextlib.suppress(ValueError):
        if kind == "exact_ip":
            return str(ipaddress.ip_address(pattern))
        if kind == "cidr":
            return str(ipaddress.ip_network(pattern, strict=False))
    return pattern


def find_entry(
    module: AnsibleModule, collection: Collection, name: str, *, ignore_case: bool = False
) -> dict[str, t.Any] | None:
    """Return the entry with this name, or None. Fail when there are several."""

    def key(value: str) -> str:
        return name_key(value) if ignore_case else value

    found = [entry for entry in collection.list() if key(entry["name"]) == key(name)]
    if len(found) > 1:
        module.fail_json(msg=f"{len(found)} entries are named {name!r}. Keep only one.")
    return found[0] if found else None


def sync_entry(
    module: AnsibleModule,
    collection: Collection,
    current: dict[str, t.Any] | None,
    fields: dict[str, t.Any],
    *,
    key: str,
    secrets: dict[str, t.Any] | None = None,
    required: t.Iterable[str] = (),
) -> dict[str, t.Any]:
    """Create, change or delete one entry to match the module's ``state``.

    :param current: The entry as it is, or None.
    :param fields: What the entry must have. A field that is left out is left alone.
    :param key: Name of the entry in the result.
    :param secrets: Fields to send that ARTEX does not return. They always count as a change, and
        stay out of the diff.
    :param required: Fields without which an entry cannot be created.
    :return: The result of the module.
    """
    if module.params["state"] == "absent":
        if current is None:
            return {"changed": False}
        if not module.check_mode:
            collection.delete(current[collection.spec.id_field])
        name = {name: current[name] for name in ("name", "kind", "pattern") if name in current}
        return {"changed": True, "diff": {"before": name, "after": {}}}

    # ARTEX leaves some empty values out of its answer.
    changes = {
        name: value
        for name, value in fields.items()
        if current is None or (current.get(name) or None) != (value or None)
    }
    if current is None:
        missing = [name for name in required if not fields.get(name)]
        if missing:
            module.fail_json(
                msg=f"The {key} does not exist. To create it, set: {', '.join(missing)}"
            )
    elif not changes and not secrets:
        return {"changed": False, key: current}

    before = {name: current.get(name) for name in changes} if current else {}
    result: dict[str, t.Any] = {"changed": True, "diff": {"before": before, "after": changes}}
    if module.check_mode:
        return {**result, key: current} if current else result
    body = {**changes, **(secrets or {})}
    if current:
        entry_id = current[collection.spec.id_field]
        collection.update(entry_id, body)
    else:
        entry_id = collection.create(body)[collection.spec.id_field]
    result[key] = collection.get(entry_id)
    return result
