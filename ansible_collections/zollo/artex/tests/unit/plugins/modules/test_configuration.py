# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Tests of the modules that build on module_utils/entry.py, and of the settings module."""

from __future__ import annotations

import pytest

from ansible_collections.zollo.artex.plugins.modules import (
    asset_intercept_rule,
    intercept_rule,
    llm_profile,
    mcp_server,
    notify_channel,
    settings,
    task_category,
    task_template,
)

RULE = {"kind": "domain_suffix", "pattern": "Example.COM."}
PROFILE = {"name": "main", "format": "openai", "model": "one", "api_key": "key"}
CHANNEL = {"name": "ops", "kind": "slack", "secrets": {"webhook": "https://hooks.example.com"}}
SERVER = {"name": "scan", "transport": "http", "server_url": "https://mcp.example.com"}

MODULES = [
    pytest.param(task_category, {"name": "External"}, None, id="task_category"),
    pytest.param(
        task_template,
        {"name": "Web", "goal": "One", "intercept_rules": [RULE]},
        {"goal": "Two"},
        id="task_template",
    ),
    pytest.param(asset_intercept_rule, RULE, {"enabled": False}, id="asset_intercept_rule"),
    pytest.param(
        intercept_rule,
        {"name": "git", "action": "ask", "pattern": "git push"},
        {"timeout_action": "deny", "timeout_seconds": 60},
        id="intercept_rule",
    ),
    pytest.param(llm_profile, PROFILE, {"model": "two"}, id="llm_profile"),
    pytest.param(
        mcp_server, {**SERVER, "env": {"TOKEN": "secret"}}, {"enabled": False}, id="mcp_server"
    ),
    pytest.param(
        notify_channel, CHANNEL, {"filter": {"min_severity": "high"}}, id="notify_channel"
    ),
]


@pytest.mark.parametrize("module, create, change", MODULES)
def test_every_step_is_idempotent(run, artex, module, create, change):
    steps = [create, {**create, "state": "absent"}]
    if change:
        steps.insert(1, {**create, **change})
    for options in steps:
        writes = len(artex.writes)
        assert run(module, check=True, **options)["changed"]
        assert len(artex.writes) == writes
        assert run(module, **options)["changed"]
        writes = len(artex.writes)
        assert not run(module, **options)["changed"]
        assert len(artex.writes) == writes


@pytest.mark.parametrize(
    "module, options, missing",
    [
        (intercept_rule, {"name": "git", "action": "ask"}, "pattern"),
        (llm_profile, {"name": "main"}, "format, model"),
        (mcp_server, {"name": "scan", "transport": "stdio"}, "command"),
        (mcp_server, {"name": "scan", "transport": "http"}, "url"),
        (notify_channel, {"name": "ops"}, "kind"),
    ],
)
def test_incomplete_entry_is_not_created(run, artex, module, options, missing):
    result = run(module, **options)
    assert result["failed"] and result["msg"].endswith(f"set: {missing}")
    assert artex.writes == []


def test_several_entries_with_the_name_fail(run, artex):
    artex.entries["/intercept/rules"] = [{"id": 1, "name": "git"}, {"id": 2, "name": "git"}]
    assert "2 entries are named" in run(intercept_rule, name="git", state="absent")["msg"]


@pytest.mark.parametrize(
    "module, options",
    [
        (llm_profile, PROFILE),
        (mcp_server, {**SERVER, "env": {"TOKEN": "secret"}}),
        (notify_channel, CHANNEL),
    ],
)
def test_secret_is_sent_again_only_on_request(run, module, options):
    run(module, **options)
    result = run(module, **options, update_secrets=True)
    assert result["changed"] and result["diff"] == {"before": {}, "after": {}}


def test_api_key_goes_with_a_new_address(run, artex):
    run(llm_profile, **PROFILE)
    run(llm_profile, **{**PROFILE, "model": "two"})
    assert "api_key" not in artex.writes[-1][2]
    run(llm_profile, **PROFILE, base_url="https://llm.example.com")
    assert artex.writes[-1][2]["api_key"] == "key"


def test_profile_is_activated_once(run):
    result = run(llm_profile, **PROFILE, active=True)
    assert result["profile"]["is_default"]
    assert not run(llm_profile, **PROFILE, active=True)["changed"]
    assert run(llm_profile, check=True, **{**PROFILE, "name": "other"}, active=True)["changed"]


def test_channel_keeps_the_filter_settings_that_are_not_named(run):
    run(notify_channel, **CHANNEL, filter={"min_severity": "high"})
    result = run(notify_channel, name="ops", filter={"on_status_change": True})
    assert result["channel"]["filter"] == {"min_severity": "high", "on_status_change": True}


def test_settings_send_only_what_differs(run, artex):
    assert not run(settings)["changed"]
    result = run(settings, settings={"workers": 5})
    assert result["changed"] and result["settings"]["workers"] == 5
    assert not run(settings, settings={"workers": 5})["changed"]
    assert run(settings, check=True, settings={"workers": 6})["changed"]
    assert artex.writes == [("PUT", "/settings", {"workers": 5})]


@pytest.mark.parametrize(
    "secrets, update_secrets, changed",
    [
        ({"tavily_search_api_key": "new"}, False, True),
        ({"tavily_search_api_key": ""}, False, False),
        ({"global_proxy": "http://proxy.example.com"}, False, False),
        ({"global_proxy": "http://proxy.example.com"}, True, True),
        ({"global_proxy": ""}, False, True),
    ],
)
def test_secret_settings(run, secrets, update_secrets, changed):
    result = run(settings, check=True, secrets=secrets, update_secrets=update_secrets)
    assert result["changed"] == changed


@pytest.mark.parametrize(
    "name, message",
    [("wokers", "no such setting: wokers"), ("global_proxy", "Move to the secrets option")],
)
def test_setting_that_would_be_ignored_fails(run, name, message):
    assert message in run(settings, settings={name: "x"})["msg"]
