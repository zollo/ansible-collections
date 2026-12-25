# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Tests of the modules that only look something up."""

from __future__ import annotations

import pytest
from digicert._http import HTTPClient

from ansible_collections.zollo.digicert.plugins.modules import (
    certcentral_organization_info,
    private_ca_authority_info,
    private_ca_template_info,
    trust_lifecycle_certificate_info,
    trust_lifecycle_profile_info,
)

ENTRIES = [{"id": number, "name": f"Example {number}"} for number in range(1, 251)]


@pytest.fixture(autouse=True)
def requests(monkeypatch):
    """Serve ENTRIES page by page, each product in its own envelope, and record the parameters."""
    recorded = []

    def request(self, method, path, *, params=None, **kwargs):
        assert method == "GET"
        recorded.append(params)
        page = ENTRIES[params["offset"] : params["offset"] + params["limit"]]
        if path == "/v3/profile":
            return page
        if path == "/organization":
            return {"organizations": page, "page": {"total": len(ENTRIES)}}
        return {"items": page, "total": len(ENTRIES)}

    monkeypatch.setattr(HTTPClient, "request", request)
    return recorded


@pytest.mark.parametrize(
    "module, key",
    [
        (certcentral_organization_info, "organizations"),
        (private_ca_authority_info, "authorities"),
        (private_ca_template_info, "templates"),
        (trust_lifecycle_profile_info, "profiles"),
    ],
)
def test_every_page_is_read_and_the_name_is_exact(run, module, key):
    assert len(run(module)[key]) == len(ENTRIES)
    assert [entry["id"] for entry in run(module, name="Example 2")[key]] == [2]


def test_certificate_filters(run, requests):
    result = run(trust_lifecycle_certificate_info, status="issued", expires_before="2027-01-31")
    assert len(result["certificates"]) == len(ENTRIES)
    assert requests[0]["status"] == "issued" and requests[0]["valid_to"] == "_2027-01-31"
