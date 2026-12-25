# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.module_utils.common.arg_spec import ArgumentSpecValidator
from artex_client import ArtexClient, NotFoundError

from ansible_collections.zollo.artex.plugins.module_utils import auth

URL = "https://artex.example.com"


class ModuleFailed(Exception):
    """Raised by FakeModule.fail_json, which ends a real module."""


class FakeModule:
    def __init__(self, **options):
        result = ArgumentSpecValidator(
            auth.auth_argument_spec(), required_one_of=auth.AUTH_REQUIRED_ONE_OF
        ).validate(options)
        self.errors = result.error_messages
        self.params = result.validated_parameters

    def fail_json(self, **kwargs):
        raise ModuleFailed(kwargs)


@pytest.fixture(autouse=True)
def calls(monkeypatch):
    """Clear the environment and record requests instead of sending them."""
    for name in ("ARTEX_URL", "ARTEX_TOKEN", "ARTEX_PASSWORD", "ARTEX_FLAVOR"):
        monkeypatch.delenv(name, raising=False)
    recorded = []

    def request(self, method, path, **kwargs):
        recorded.append((method, path, self.token))
        return {"token": "session"} if path == "/auth/login" else {}

    monkeypatch.setattr(ArtexClient, "request", request)
    return recorded


def test_token_is_used_without_login_or_logout(calls):
    with auth.artex_client(FakeModule(url=URL, token="saved", password="unused")) as client:
        client.get("/tasks")
    assert calls == [("GET", "/tasks", "saved")]


def test_password_opens_and_closes_a_session(calls):
    with auth.artex_client(FakeModule(url=URL, password="secret")) as client:
        client.get("/tasks")
    assert calls == [
        ("POST", "/auth/login", None),
        ("GET", "/tasks", "session"),
        ("POST", "/auth/logout", "session"),
    ]


def test_session_is_closed_when_the_module_exits_inside_the_block(calls):
    with pytest.raises(SystemExit):
        with auth.artex_client(FakeModule(url=URL, password="secret")):
            raise SystemExit(0)
    assert calls[-1] == ("POST", "/auth/logout", "session")


def test_options_fall_back_to_the_environment(monkeypatch):
    monkeypatch.setenv("ARTEX_URL", URL)
    monkeypatch.setenv("ARTEX_TOKEN", "from-env")
    module = FakeModule()
    assert module.errors == []
    assert (module.params["url"], module.params["token"]) == (URL, "from-env")


def test_credentials_are_required():
    assert "one of the following is required: token, password" in FakeModule(url=URL).errors


def test_api_error_fails_the_module_with_its_status():
    with pytest.raises(ModuleFailed) as failure:
        with auth.artex_client(FakeModule(url=URL, token="saved")):
            raise NotFoundError(404, "task not found")
    assert failure.value.args[0] == {
        "msg": "ARTEX request failed: 404 task not found",
        "http_status": 404,
    }


@pytest.mark.parametrize("options", [{"url": "artex"}, {"url": URL, "ca_path": "/missing.pem"}])
def test_bad_connection_options_fail_the_module(options):
    with pytest.raises(ModuleFailed, match="Invalid ARTEX connection options"):
        with auth.artex_client(FakeModule(token="saved", **options)):
            pass


def test_missing_sdk_points_to_the_release_page(monkeypatch):
    monkeypatch.setattr(auth, "SDK_IMPORT_ERROR", "Traceback")
    with pytest.raises(ModuleFailed, match=auth.SDK_URL):
        with auth.artex_client(FakeModule(url=URL, token="saved")):
            pass
