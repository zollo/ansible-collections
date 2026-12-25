# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.module_utils.common.arg_spec import ArgumentSpecValidator
from digicert import (
    CertCentralClient,
    NotFoundError,
    PrivateCAClient,
    TrustLifecycleClient,
)

from ansible_collections.zollo.digicert.plugins.module_utils import auth

PRODUCTS = [
    pytest.param(
        auth.certcentral_argument_spec,
        auth.certcentral_client,
        CertCentralClient,
        "CERTCENTRAL",
        id="certcentral",
    ),
    pytest.param(
        auth.private_ca_argument_spec,
        auth.private_ca_client,
        PrivateCAClient,
        "PRIVATE_CA",
        id="private_ca",
    ),
    pytest.param(
        auth.trust_lifecycle_argument_spec,
        auth.trust_lifecycle_client,
        TrustLifecycleClient,
        "TLM",
        id="trust_lifecycle",
    ),
]


class ModuleFailed(Exception):
    """Raised by FakeModule.fail_json, which ends a real module."""


class FakeModule:
    def __init__(self, spec, **options):
        rules = {}
        if "client_cert" in spec:
            rules = {
                "required_one_of": auth.ONE_REQUIRED_ONE_OF,
                "required_by": auth.ONE_REQUIRED_BY,
            }
        result = ArgumentSpecValidator(spec, **rules).validate(options)
        self.errors = result.error_messages
        self.params = result.validated_parameters

    def fail_json(self, **kwargs):
        raise ModuleFailed(kwargs)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.delenv("DIGICERT_API_KEY", raising=False)
    for product in ("CERTCENTRAL", "PRIVATE_CA", "TLM"):
        monkeypatch.delenv(f"DIGICERT_{product}_API_KEY", raising=False)
        monkeypatch.delenv(f"DIGICERT_{product}_BASE_URL", raising=False)


@pytest.mark.parametrize("spec, connect, expected, product", PRODUCTS)
def test_each_product_opens_its_own_client(spec, connect, expected, product):
    with connect(FakeModule(spec(), api_key="key")) as client:
        assert isinstance(client, expected)


@pytest.mark.parametrize("spec, connect, expected, product", PRODUCTS)
def test_product_key_wins_over_the_shared_key(monkeypatch, spec, connect, expected, product):
    monkeypatch.setenv("DIGICERT_API_KEY", "shared")
    assert FakeModule(spec()).params["api_key"] == "shared"
    monkeypatch.setenv(f"DIGICERT_{product}_API_KEY", "own")
    assert FakeModule(spec()).params["api_key"] == "own"


@pytest.mark.parametrize("spec, connect, expected, product", PRODUCTS)
def test_credentials_are_required(spec, connect, expected, product):
    assert FakeModule(spec()).errors


def test_client_key_needs_client_cert():
    module = FakeModule(auth.private_ca_argument_spec(), api_key="key", client_key="/tls.key")
    assert module.errors == ["missing parameter(s) required by 'client_key': client_cert"]


def test_region_selects_the_european_platform():
    module = FakeModule(auth.certcentral_argument_spec(), api_key="key", region="eu")
    with auth.certcentral_client(module) as client:
        assert client.base_url == "https://certcentral.digicert.eu/services/v2"


def test_base_url_overrides_the_default_host():
    url = "https://one.example.com/mpki/api"
    module = FakeModule(auth.trust_lifecycle_argument_spec(), api_key="key", base_url=url)
    with auth.trust_lifecycle_client(module) as client:
        assert client.base_url == url


@pytest.mark.parametrize("option", ["ca_path", "client_cert"])
def test_unreadable_pem_file_fails_the_module(option):
    options = {"api_key": "key", option: "/missing.pem"}
    module = FakeModule(auth.private_ca_argument_spec(), **options)
    with pytest.raises(ModuleFailed, match="Invalid DigiCert connection options"):
        with auth.private_ca_client(module):
            pass


def test_api_error_fails_the_module_with_its_status():
    module = FakeModule(auth.certcentral_argument_spec(), api_key="key")
    with pytest.raises(ModuleFailed) as failure:
        with auth.certcentral_client(module):
            raise NotFoundError("no such order", status_code=404)
    assert failure.value.args[0] == {
        "msg": "DigiCert request failed: [404] no such order",
        "http_status": 404,
    }


def test_missing_sdk_points_to_the_release_page(monkeypatch):
    monkeypatch.setattr(auth, "SDK_IMPORT_ERROR", "Traceback")
    module = FakeModule(auth.certcentral_argument_spec(), api_key="key")
    with pytest.raises(ModuleFailed, match=auth.SDK_URL):
        with auth.certcentral_client(module):
            pass
