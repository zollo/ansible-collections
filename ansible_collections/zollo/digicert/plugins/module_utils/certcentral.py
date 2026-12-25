# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Helpers shared by the CertCentral modules."""

from __future__ import annotations

import typing as t

if t.TYPE_CHECKING:
    from digicert import CertCentralClient


def list_domains(
    client: CertCentralClient, name: str | None = None, status: str | None = None
) -> list[dict[str, t.Any]]:
    """Return the domains of the account, active and inactive ones unless a status is given.

    :param name: Only return the domain with exactly this name.
    """
    filters = {"search": name.lower(), "search_criteria": "exact"} if name else {}
    # DigiCert does not say which domains it lists without a status, so ask for each.
    domains = [
        domain
        for wanted in ([status] if status else ["active", "inactive"])
        for domain in client.domains.iter(filters={**filters, "status": wanted})
    ]
    return [d for d in domains if not name or d["name"].lower() == name.lower()]


def get_domain(client: CertCentralClient, domain_id: int) -> dict[str, t.Any]:
    """Return a domain with its validations and its DCV token."""
    return client.domains.get(domain_id, include_dcv=True, include_validation=True)
