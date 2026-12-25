# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import datetime

import pytest

from ansible_collections.zollo.digicert.plugins.modules import (
    certcentral_order,
    certcentral_order_info,
)

ORDER = {
    "product_name_id": "ssl_basic",
    "common_name": "www.example.com",
    "dns_names": ["example.com"],
    "csr": "CSR",
    "validity_years": 1,
    "organization_id": 9,
}


def test_order_is_placed_once(run, certcentral):
    first = run(certcentral_order, **ORDER)
    assert first["changed"] and first["order"]["status"] == "pending"
    assert first["submission"]["dcv_random_value"] == "token"
    assert certcentral.writes == [
        (
            "POST",
            "/order/certificate/ssl_basic",
            {
                "certificate": {
                    "common_name": "www.example.com",
                    "dns_names": ["example.com"],
                    "csr": "CSR",
                    "signature_hash": "sha256",
                },
                "order_validity": {"years": 1},
                "organization": {"id": 9},
            },
        )
    ]
    second = run(certcentral_order, **ORDER)
    assert not second["changed"] and second["order"]["id"] == 1
    assert len(certcentral.orders) == 1


@pytest.mark.parametrize(
    "existing, places_order",
    [
        ({}, True),
        ({"dns_names": ["example.com"]}, False),
        ({"dns_names": ["EXAMPLE.com", "added.example.com"]}, False),
        ({"dns_names": ["example.com"], "status": "reissue_pending"}, False),
        ({"dns_names": ["example.com"], "status": "revoked"}, True),
        ({"dns_names": ["example.com"], "status": "expired"}, True),
        ({"dns_names": ["example.com"], "product": {"name_id": "ssl_ev_basic"}}, True),
    ],
)
def test_only_an_active_order_that_covers_the_names_matches(
    run, certcentral, existing, places_order
):
    certcentral.add_order(**existing)
    assert run(certcentral_order, **ORDER)["changed"] == places_order


def test_match_is_found_on_a_later_page(run, certcentral):
    for _number in range(150):
        certcentral.add_order(status="revoked")
    certcentral.add_order(dns_names=["example.com"])
    assert run(certcentral_order, **ORDER)["order"]["id"] == 151


def test_alternative_order_id_is_all_that_counts(run, certcentral):
    certcentral.add_order(dns_names=["example.com"])
    assert run(certcentral_order, **ORDER, alternative_order_id="web-1")["changed"]
    other = {**ORDER, "common_name": "other.example.com"}
    assert not run(certcentral_order, **other, alternative_order_id="web-1")["changed"]


def test_order_without_csr_fails_only_when_nothing_matches(run, certcentral):
    options = {"product_name_id": "ssl_basic", "common_name": "www.example.com"}
    assert "Set csr" in run(certcentral_order, **options)["msg"]
    certcentral.add_order()
    assert not run(certcentral_order, **options)["changed"]


def in_days(days):
    return (datetime.datetime.now(datetime.UTC) + datetime.timedelta(days)).date()


@pytest.mark.parametrize(
    "certificate_days, order_days, renew_days, action",
    [
        (20, 200, None, "none"),
        (31, 200, 30, "none"),
        (30, 200, 30, "reissue"),
        (30, 31, 30, "reissue"),
        (30, 30, 30, "renew"),
        (5, 5, 30, "renew"),
    ],
)
def test_expiring_certificate_is_replaced(
    run, certcentral, certificate_days, order_days, renew_days, action
):
    certcentral.add_order(
        dns_names=["example.com"],
        days_remaining=certificate_days,
        order_valid_till=str(in_days(order_days)),
    )
    options = {**ORDER, "renew_days": renew_days}
    checked = run(certcentral_order, check=True, **options)
    assert (checked["action"], checked["changed"]) == (action, action != "none")
    assert certcentral.writes == []

    result = run(certcentral_order, **options)
    assert result["action"] == action
    if action == "reissue":
        assert certcentral.writes == [
            (
                "POST",
                "/order/certificate/1/reissue",
                {
                    "certificate": {
                        "common_name": "www.example.com",
                        "dns_names": ["example.com"],
                        "csr": "CSR",
                        "signature_hash": "sha256",
                    }
                },
            )
        ]
    if action == "renew":
        assert result["order"]["id"] == 2
        assert certcentral.writes[0][2]["renewal_of_order_id"] == 1
    # The reissue waits for approval and the renewal is pending, and both must count.
    assert not run(certcentral_order, **options)["changed"]


def test_replacement_needs_a_csr(run, certcentral):
    certcentral.add_order(days_remaining=1, order_valid_till=str(in_days(200)))
    options = {"product_name_id": "ssl_basic", "common_name": "www.example.com", "renew_days": 30}
    result = run(certcentral_order, **options)
    assert result["msg"] == "Order 1 is about to expire. Set csr to reissue the certificate."


@pytest.mark.parametrize(
    "status, options",
    [
        ("revoked", ORDER),
        ("pending", {"order_id": 1, "state": "canceled"}),
        ("issued", {"order_id": 1, "state": "revoked"}),
    ],
)
def test_check_mode_reports_the_change_and_writes_nothing(run, certcentral, status, options):
    certcentral.add_order(status=status)
    assert run(certcentral_order, check=True, **options)["changed"]
    assert certcentral.writes == []


def test_cancel_is_idempotent(run, certcentral):
    certcentral.add_order(status="pending")
    result = run(certcentral_order, order_id=1, state="canceled")
    assert result["changed"] and result["order"]["status"] == "canceled"
    assert not run(certcentral_order, order_id=1, state="canceled")["changed"]


@pytest.mark.parametrize("skip_approval", [True, False])
def test_revoke_is_idempotent(run, certcentral, skip_approval):
    certcentral.add_order()
    options = {"order_id": 1, "state": "revoked", "skip_approval": skip_approval}
    assert run(certcentral_order, **options)["changed"]
    assert not run(certcentral_order, **options)["changed"]
    assert len(certcentral.writes) == 1


@pytest.mark.parametrize(
    "status, state, message",
    [
        ("issued", "canceled", "Use state=revoked"),
        ("reissue_pending", "canceled", "Use state=revoked"),
        ("pending", "revoked", "Use state=canceled"),
    ],
)
def test_wrong_way_to_end_an_order_fails(run, certcentral, status, state, message):
    certcentral.add_order(status=status)
    assert message in run(certcentral_order, order_id=1, state=state)["msg"]
    assert certcentral.writes == []


def test_info_filters(run, certcentral):
    certcentral.add_order()
    certcentral.add_order("api.example.com", status="revoked")

    def ids(**options):
        return [order["id"] for order in run(certcentral_order_info, **options)["orders"]]

    assert ids() == [1, 2]
    assert ids(status="revoked") == ids(common_name="api.example.com") == ids(order_id=2) == [2]
    assert ids(order_id=9) == []
