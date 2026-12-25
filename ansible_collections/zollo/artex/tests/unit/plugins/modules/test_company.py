# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.zollo.artex.plugins.modules import company, company_info

ACME = [{"kind": "domain", "value": "acme.example"}]


def domains(result):
    return [rule["domain"] for rule in result["company"]["scope"]]


def test_create_is_idempotent(run, artex):
    first = run(company, name="Acme", scope=ACME)
    assert first["changed"] and domains(first) == ["acme.example"]
    writes = len(artex.writes)
    second = run(company, name=" ACME ", scope=ACME)
    assert not second["changed"] and second["company"]["name"] == "Acme"
    assert len(artex.writes) == writes


@pytest.mark.parametrize(
    "options",
    [
        {"name": "New", "scope": ACME},
        {"name": "Acme", "scope": [{"value": "other.example"}], "purge_scope": True},
        {"name": "Acme", "state": "absent"},
    ],
)
def test_check_mode_reports_the_change_and_writes_nothing(run, artex, options):
    run(company, name="Acme", scope=ACME)
    artex.writes.clear()
    result = run(company, check=True, **options)
    assert result["changed"] and result["diff"]["before"] != result["diff"]["after"]
    assert artex.writes == []


def test_scope_is_added_to_and_only_purged_on_request(run):
    run(company, name="Acme", scope=ACME)
    other = [{"value": "other.example"}]
    assert domains(run(company, name="Acme", scope=other)) == ["acme.example", "other.example"]
    assert domains(run(company, name="Acme", scope=other, purge_scope=True)) == ["other.example"]
    assert not run(company, name="Acme", scope=other, purge_scope=True)["changed"]
    assert domains(run(company, name="Acme")) == ["other.example"]


def test_other_spelling_of_a_stored_rule_is_not_a_change(run):
    run(company, name="Acme", scope=ACME)
    scope = [*ACME, {"value": "https://ACME.example/"}]
    assert not run(company, name="Acme", scope=scope)["changed"]
    assert not run(company, name="Acme", scope=scope, purge_scope=True)["changed"]


@pytest.mark.parametrize("exists", [False, True])
def test_rejected_rules_fail_the_task(run, exists):
    if exists:
        run(company, name="Acme")
    result = run(company, name="Acme", scope=[*ACME, {"kind": "domain", "value": "not valid"}])
    assert result["failed"] and result["changed"]
    assert "not valid: not a domain" in result["msg"]


def test_delete_is_idempotent(run, artex):
    run(company, name="Acme")
    assert run(company, name="acme", state="absent", delete_assets=True)["changed"]
    assert artex.writes[-1] == ("DELETE", "/companies/1", {"delete_assets": True})
    assert not run(company, name="acme", state="absent")["changed"]


def test_info_returns_all_or_one(run):
    run(company, name="Acme")
    run(company, name="Umbrella")
    assert [c["name"] for c in run(company_info)["companies"]] == ["Acme", "Umbrella"]
    assert [c["name"] for c in run(company_info, name="umbrella")["companies"]] == ["Umbrella"]
    assert run(company_info, name="nobody")["companies"] == []
