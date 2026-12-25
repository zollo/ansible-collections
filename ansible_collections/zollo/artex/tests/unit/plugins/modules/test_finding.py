# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.zollo.artex.plugins.modules import finding, finding_info


@pytest.fixture(autouse=True)
def findings(artex):
    artex.findings = [
        {"id": str(number), "name": "Bypass", "severity": "high", "status": "pending", "task_id": 3}
        for number in range(1, 451)
    ]
    artex.findings[16]["severity"] = "low"
    return artex.findings


def test_review_is_idempotent(run, artex):
    options = {"finding_id": 17, "status": "confirmed", "severity": "low"}
    result = run(finding, **options)
    assert result["changed"] and result["finding"]["status"] == "confirmed"
    assert result["diff"]["before"]["status"] == "pending"
    assert result["diff"]["after"]["status"] == "confirmed"
    assert artex.writes == [("PATCH", "/exploration/findings/17", {"status": "confirmed"})]
    assert not run(finding, **options)["changed"]


@pytest.mark.parametrize("options", [{"status": "fixed"}, {"state": "absent"}])
def test_check_mode_reports_the_change_and_writes_nothing(run, artex, options):
    assert run(finding, check=True, finding_id=17, **options)["changed"]
    assert artex.writes == []


def test_delete_is_idempotent(run):
    assert run(finding, finding_id=17, state="absent")["changed"]
    assert not run(finding, finding_id=17, state="absent")["changed"]


def test_missing_finding_cannot_be_changed(run):
    result = run(finding, finding_id=999, status="fixed")
    assert result["failed"] and result["msg"] == "Finding 999 does not exist."


def test_info_reads_every_page(run):
    assert len(run(finding_info)["findings"]) == 450


def test_info_filters(run):
    found = run(finding_info, task_id=3, severity="low")["findings"]
    assert [entry["id"] for entry in found] == ["17"]
    assert run(finding_info, finding_id=17)["findings"] == found
    assert run(finding_info, finding_id=999)["findings"] == []
