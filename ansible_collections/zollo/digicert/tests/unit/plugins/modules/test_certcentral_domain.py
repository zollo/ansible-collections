# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.zollo.digicert.plugins.modules import (
    certcentral_domain,
    certcentral_domain_info,
)


def test_add_is_idempotent(run, certcentral):
    options = {"name": "www.Example.com", "organization_id": 9, "dcv_method": "dns-txt-token"}
    first = run(certcentral_domain, **options)
    assert first["changed"] and first["domain"]["validations"][0]["status"] == "pending"
    assert certcentral.writes == [
        (
            "POST",
            "/domain",
            {
                "name": "example.com",
                "organization": {"id": 9},
                "validations": [{"type": "ov"}],
                "dcv_method": "dns-txt-token",
            },
        )
    ]
    assert not run(certcentral_domain, **options)["changed"]


def test_similar_name_does_not_match(run, certcentral):
    certcentral.add_domain("shop.example.com")
    assert "Set organization_id" in run(certcentral_domain, name="example.com")["msg"]


def test_update_changes_only_what_differs(run, certcentral):
    certcentral.add_domain(is_active=False)
    options = {"name": "example.com", "validations": ["ev", "ov"], "dcv_method": "http-token"}
    result = run(certcentral_domain, **options)
    assert result["diff"]["after"] == {
        "name": "example.com",
        "is_active": True,
        "dcv_method": "http-token",
        "validations": ["ev", "ov"],
    }
    assert [path for _method, path, _body in certcentral.writes] == [
        "/domain/1/activate",
        "/domain/1/dcv/method",
        "/domain/1/validation",
    ]
    assert certcentral.writes[-1][2] == {"validations": [{"type": "ev"}]}
    assert not run(certcentral_domain, **options)["changed"]


def test_expired_validation_is_submitted_again(run, certcentral):
    certcentral.add_domain(validations=[{"type": "ov", "status": "expired"}])
    assert not run(certcentral_domain, name="example.com")["changed"]
    assert run(certcentral_domain, name="example.com", validations=["ov"])["changed"]


@pytest.mark.parametrize("state", ["inactive", "absent"])
def test_ending_a_domain_is_idempotent(run, certcentral, state):
    certcentral.add_domain()
    assert run(certcentral_domain, name="example.com", state=state)["changed"]
    assert not run(certcentral_domain, name="example.com", state=state)["changed"]
    assert not run(certcentral_domain, name="missing.com", state=state)["changed"]


@pytest.mark.parametrize(
    "options",
    [
        {"name": "new.com", "organization_id": 9},
        {"name": "example.com", "dcv_method": "http-token"},
        {"name": "example.com", "state": "inactive"},
        {"name": "example.com", "state": "absent"},
    ],
)
def test_check_mode_reports_the_change_and_writes_nothing(run, certcentral, options):
    certcentral.add_domain()
    assert run(certcentral_domain, check=True, **options)["changed"]
    assert certcentral.writes == []


def test_info_filters(run, certcentral):
    certcentral.add_domain("example.com")
    certcentral.add_domain("old.com", is_active=False)

    def names(**options):
        return [domain["name"] for domain in run(certcentral_domain_info, **options)["domains"]]

    assert names() == ["example.com", "old.com"]
    assert names(status="inactive") == names(name="old.com") == ["old.com"]
    assert names(name="nobody.com") == []
