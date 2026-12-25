# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""An in-memory CertCentral that answers the SDK, and a way to run a module against it."""

from __future__ import annotations

import json
import re

import pytest
from ansible.module_utils.testing import patch_module_args
from digicert import NotFoundError
from digicert._http import HTTPClient


class FakeCertCentral:
    """Keeps orders and domains, and records the requests that change something."""

    def __init__(self):
        self.orders = []
        self.domains = []
        self.certificate = b"-----BEGIN CERTIFICATE-----\none\n"
        self.writes = []
        self.downloads = []
        self.routes = [
            ("GET", r"/order/certificate", self.list_orders),
            ("GET", r"/order/certificate/(\d+)", self.get_order),
            ("GET", r"/order/alternate/(.+)", self.get_alternative),
            ("POST", r"/order/certificate/([a-z]\w+)", self.create_order),
            ("POST", r"/order/certificate/(\d+)/reissue", self.reissue_order),
            ("PUT", r"/order/certificate/(\d+)/status", self.cancel_order),
            ("PUT", r"/order/certificate/(\d+)/revoke", self.revoke_order),
            ("GET", r"/domain", self.list_domains),
            ("GET", r"/domain/(\d+)", self.get_domain),
            ("POST", r"/domain", self.create_domain),
            ("DELETE", r"/domain/(\d+)", self.delete_domain),
            ("PUT", r"/domain/(\d+)/(activate|deactivate)", self.switch_domain),
            ("PUT", r"/domain/(\d+)/dcv/method", self.change_dcv_method),
            ("POST", r"/domain/(\d+)/validation", self.validate_domain),
        ]

    def request(self, method, path, *, params=None, json=None, **kwargs):
        if method != "GET":
            self.writes.append((method, path, json))
        self.params, self.body = params or {}, json
        for route_method, pattern, handler in self.routes:
            match = re.fullmatch(pattern, path)
            if method == route_method and match:
                return handler(*match.groups())
        raise AssertionError(f"unexpected request: {method} {path}")

    @staticmethod
    def find(entries, entry_id):
        for entry in entries:
            if entry["id"] == int(entry_id):
                return entry
        raise NotFoundError("not found", status_code=404)

    def page(self, key, entries):
        start = self.params["offset"]
        items = entries[start : start + self.params["limit"]]
        return {key: items, "page": {"total": len(entries)}}

    # Orders

    def add_order(self, common_name="www.example.com", status="issued", **fields):
        order = {
            "id": len(self.orders) + 1,
            "status": status,
            "product": {"name_id": "ssl_basic"},
            "requests": [],
            **fields,
            "certificate": {
                "common_name": common_name,
                "dns_names": [common_name, *fields.get("dns_names", [])],
                "days_remaining": fields.get("days_remaining", 199),
            },
        }
        self.orders.append(order)
        return order

    def list_orders(self):
        wanted = {
            "common_name": lambda order: order["certificate"]["common_name"],
            "status": lambda order: order["status"],
            "product_name_id": lambda order: order["product"]["name_id"],
        }
        found = [
            order
            for order in self.orders
            if all(
                self.params.get(f"filters[{name}]") in (None, value(order))
                for name, value in wanted.items()
            )
        ]
        return self.page("orders", found)

    def get_order(self, order_id):
        return dict(self.find(self.orders, order_id))

    def get_alternative(self, alternative_id):
        found = [o for o in self.orders if o.get("alternative_order_id") == alternative_id]
        if not found:
            raise NotFoundError("not found", status_code=404)
        return {"orders": [{"order_id": o["id"], "status": o["status"]} for o in found]}

    def create_order(self, product):
        order = self.add_order(
            self.body["certificate"]["common_name"],
            "pending",
            product={"name_id": product},
            dns_names=self.body["certificate"].get("dns_names", []),
            alternative_order_id=self.body.get("alternative_order_id"),
        )
        return {"id": order["id"], "dcv_random_value": "token"}

    def reissue_order(self, order_id):
        order = self.find(self.orders, order_id)
        if self.body.get("skip_approval"):
            order["certificate"]["days_remaining"] = 199
        else:
            order["requests"].append({"type": "reissue", "status": "pending"})
        return {"id": order["id"]}

    def cancel_order(self, order_id):
        assert self.body["note"]
        self.find(self.orders, order_id)["status"] = self.body["status"]

    def revoke_order(self, order_id):
        order = self.find(self.orders, order_id)
        if self.body.get("skip_approval"):
            order["status"] = "revoked"
        else:
            order["requests"].append({"type": "revoke", "status": "pending"})

    # Domains

    def add_domain(self, name="example.com", **fields):
        domain = {
            "id": len(self.domains) + 1,
            "name": name,
            "is_active": True,
            "dcv_method": "email",
            "validations": [{"type": "ov", "status": "active"}],
            **fields,
        }
        self.domains.append(domain)
        return domain

    def list_domains(self):
        search, status = self.params.get("filters[search]"), self.params["filters[status]"]
        return self.page(
            "domains",
            [
                domain
                for domain in self.domains
                if domain["is_active"] == (status == "active")
                and (search is None or search in domain["name"])
            ],
        )

    def get_domain(self, domain_id):
        assert self.params == {"include_dcv": True, "include_validation": True}
        return dict(self.find(self.domains, domain_id))

    def create_domain(self):
        domain = self.add_domain(
            self.body["name"],
            dcv_method=self.body.get("dcv_method", "email"),
            validations=[{**kind, "status": "pending"} for kind in self.body["validations"]],
        )
        return {"id": domain["id"]}

    def delete_domain(self, domain_id):
        self.domains.remove(self.find(self.domains, domain_id))

    def switch_domain(self, domain_id, action):
        self.find(self.domains, domain_id)["is_active"] = action == "activate"

    def change_dcv_method(self, domain_id):
        self.find(self.domains, domain_id).update(self.body)

    def validate_domain(self, domain_id):
        domain = self.find(self.domains, domain_id)
        new = [{**kind, "status": "pending"} for kind in self.body["validations"]]
        domain["validations"] = [*domain["validations"], *new]


@pytest.fixture(autouse=True)
def certcentral(monkeypatch):
    server = FakeCertCentral()

    def request(self, method, path, **kwargs):
        return server.request(method, path, **kwargs)

    def get_bytes(self, path, **kwargs):
        server.downloads.append(path)
        return server.certificate

    monkeypatch.setattr(HTTPClient, "request", request)
    monkeypatch.setattr(HTTPClient, "get_bytes", get_bytes)
    return server


@pytest.fixture
def run(capsys):
    """Run a module's main() and return its result."""

    def run_module(module, check=False, **options):
        arguments = {"api_key": "not-a-real-credential", **options, "_ansible_check_mode": check}
        with patch_module_args(arguments), pytest.raises(SystemExit):
            module.main()
        return json.loads(capsys.readouterr().out)

    return run_module
