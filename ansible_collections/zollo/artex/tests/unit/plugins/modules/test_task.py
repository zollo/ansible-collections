# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.zollo.artex.plugins.modules import task, task_info

GOAL = (
    "Assess https://shop.acme.example for authentication bypass. Success is a reproducible "
    "request that reaches an authenticated page without valid credentials."
)


def test_create_is_idempotent(run, artex):
    options = {"name": "Acme", "goal": GOAL, "company_ids": [1], "time_limit": 60, "pinned": True}
    first = run(task, **options)
    assert first["changed"] and first["task"]["pinned"]
    assert artex.writes[0][2] == {
        "name": "Acme",
        "goal": GOAL,
        "company_ids": [1],
        "timeout_seconds": 60,
    }
    assert not run(task, **options)["changed"]
    assert len(artex.tasks) == 1


@pytest.mark.parametrize(
    "options, message",
    [
        ({"name": "Acme"}, "Set goal to create it"),
        ({"name": "Acme", "goal": GOAL, "state": "paused"}, "starts a new task at once"),
        ({"task_id": "7", "goal": GOAL}, "Task 7 does not exist"),
        ({"goal": GOAL}, "one of the following is required: name, task_id"),
        ({"name": "Acme", "goal": "short"}, "goal is too short"),
    ],
)
def test_task_that_cannot_be_created_fails(run, artex, options, message):
    result = run(task, **options)
    assert result["failed"] and message in result["msg"]
    assert artex.tasks == []


def test_pause_and_resume_are_idempotent(run, artex):
    artex.add_task(name="Acme")
    for state, status in (("paused", "paused"), ("running", "running")):
        result = run(task, name="Acme", state=state)
        assert result["changed"] and result["task"]["status"] == status
        assert not run(task, name="Acme", state=state)["changed"]


def test_present_does_not_resume_a_paused_task(run, artex):
    artex.add_task(name="Acme", paused=True, status="paused")
    assert not run(task, name="Acme")["changed"]


@pytest.mark.parametrize("state", ["running", "paused"])
def test_finished_task_is_left_alone(run, artex, state):
    artex.add_task(name="Acme", status="done")
    assert not run(task, name="Acme", state=state)["changed"]


def test_update_sends_only_what_differs(run, artex):
    artex.add_task(name="Old", pinned=True, category_id=4)
    result = run(task, task_id="1", name="New", pinned=True, category_id=0)
    assert result["changed"] and result["task"]["name"] == "New"
    assert result["diff"] == {
        "before": {"name": "Old", "category_id": 4},
        "after": {"name": "New", "category_id": None},
    }
    assert artex.writes == [
        ("PATCH", "/tasks/1", {"name": "New"}),
        ("PATCH", "/tasks/1/category", {"category_id": None}),
    ]


@pytest.mark.parametrize(
    "options",
    [
        {"name": "New", "goal": GOAL, "pinned": True},
        {"name": "Acme", "state": "paused", "pinned": True},
        {"name": "Acme", "state": "absent"},
    ],
)
def test_check_mode_reports_the_change_and_writes_nothing(run, artex, options):
    artex.add_task(name="Acme")
    assert run(task, check=True, **options)["changed"]
    assert artex.writes == []


def test_ambiguous_name_fails(run, artex):
    artex.add_task(name="Acme")
    artex.add_task(name="Acme")
    assert "Set task_id to one of: 1, 2" in run(task, name="Acme", state="absent")["msg"]
    assert len(artex.tasks) == 2


def test_delete_keeps_the_data_that_is_not_named(run, artex):
    artex.add_task(name="Acme")
    assert run(task, name="Acme", state="absent", delete_data=["traffic"])["changed"]
    assert artex.writes[-1][2] == {
        "delete_assets": False,
        "delete_traffic": True,
        "delete_files": False,
        "delete_findings": False,
        "delete_llm_records": False,
    }
    assert not run(task, name="Acme", state="absent")["changed"]


def test_info_filters(run, artex):
    artex.add_task(name="Acme", company_ids=[1])
    artex.add_task(name="Umbrella", company_ids=[2])

    def ids(**options):
        return [entry["id"] for entry in run(task_info, **options)["tasks"]]

    assert ids() == ["1", "2"]
    assert ids(company_id=2) == ids(name="Umbrella") == ids(task_id="2") == ["2"]
    assert ids(task_id="9") == []
