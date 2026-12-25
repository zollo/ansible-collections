# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""An in-memory ARTEX server that answers the SDK, and a way to run a module against it."""

from __future__ import annotations

import json

import pytest
from ansible.module_utils.testing import patch_module_args
from artex_client import SPECS, ArtexClient, BadRequestError, ConflictError, NotFoundError


class FakeArtex:
    """Keeps companies, tasks and findings, and records the requests that change something."""

    def __init__(self):
        self.companies = []
        self.tasks = []
        self.findings = []
        self.settings = {"workers": 3, "tavily_key_set": False, "global_proxy_set": True}
        # Configuration, by the path that ARTEX serves it on. See SPECS of the SDK.
        self.entries = {
            "/task-categories": [],
            "/task-templates": [],
            "/asset-intercept/rules": [],
            "/intercept/rules": [],
            "/llm/profiles": [],
            "/mcp": [],
            "/notify/channels": [],
        }
        self.writes = []

    def serve_entry(self, entries, method, entry_id, body):
        """Keep configuration the way ARTEX does, which hides secrets when it returns them."""
        if method == "GET":
            keys = {spec.path: spec.list_key for spec in SPECS.values()}
            path = next(path for path, stored in self.entries.items() if stored is entries)
            return {keys[path]: [dict(entry) for entry in entries]}
        if method == "DELETE":
            entries.remove(self.find(entries, entry_id, "entry"))
            return {}
        body = dict(body)
        if body.pop("api_key", None):
            body["api_key_hint"] = "...key"
        if "env" in body:
            body["env"] = dict.fromkeys(body["env"], "__masked__")
        if "webhook" in body.get("config", {}):
            body["config"] = {**body["config"], "webhook": "__masked__"}
        entry_id = entry_id or body.get("id")
        if entry_id:
            entry = self.find(entries, str(entry_id), "entry")
        else:
            entry = {"id": len(entries) + 1, "is_default": False, "config": {}, "filter": {}}
            entries.append(entry)
        entry.update(body)
        return {"id": entry["id"]}

    def request(self, method, path, *, params=None, json=None, **kwargs):
        if method != "GET":
            self.writes.append((method, path, json))
        if path == "/settings":
            self.settings.update(json or {})
            return dict(self.settings)
        if path == "/llm/profiles/active":
            for profile in self.entries["/llm/profiles"]:
                profile["is_default"] = profile["id"] == json["id"]
            return {}
        for base, entries in self.entries.items():
            if path == base or path.startswith(f"{base}/"):
                return self.serve_entry(entries, method, path.removeprefix(base).strip("/"), json)
        params = {key: value for key, value in (params or {}).items() if value is not None}
        kind, *rest = path.removeprefix("/exploration").strip("/").split("/")
        return getattr(self, f"{method.lower()}_{kind}")(rest, params, json or {})

    @staticmethod
    def find(entries, entry_id, what):
        for entry in entries:
            if str(entry["id"]) == entry_id:
                return entry
        raise NotFoundError(404, f"{what} not found")

    # Companies. ARTEX stores the bare host name of a domain rule.

    def store_rules(self, company, rules):
        added, errors = 0, []
        for rule in rules:
            value = rule["value"]
            if " " in value:
                errors.append(f"{value}: not a domain")
                continue
            domain = value.lower().removeprefix("https://").strip("/")
            if domain not in [stored["domain"] for stored in company["scope"]]:
                company["scope"].append({"kind": "domain", "domain": domain, "raw": value})
                added += 1
        return added, errors

    def get_companies(self, rest, params, body):
        return self.companies

    def post_companies(self, rest, params, body):
        if not rest:
            if any(c["name"].lower() == body["name"].lower() for c in self.companies):
                raise ConflictError(409, "Company name already exists")
            company = {"id": len(self.companies) + 1, "name": body["name"], "scope": []}
            self.companies.append(company)
            added, errors = self.store_rules(company, body["scope"])
            return {
                "id": company["id"],
                "scope_added": added,
                "scope_invalid": len(errors),
                "scope_errors": errors,
            }
        company = self.find(self.companies, rest[0], "company")
        if body["reset"]:
            company["scope"] = []
        added, errors = self.store_rules(company, body["scope"])
        return {"added": added, "invalid": len(errors), "errors": errors}

    def delete_companies(self, rest, params, body):
        self.companies.remove(self.find(self.companies, rest[0], "company"))

    # Tasks

    def add_task(self, **fields):
        task = {
            "id": str(len(self.tasks) + 1),
            "name": "",
            "status": "running",
            "paused": False,
            "pinned": False,
            "target_gate": False,
            "company_ids": [],
            **fields,
        }
        self.tasks.append(task)
        return task

    def get_tasks(self, rest, params, body):
        if rest:
            return dict(self.find(self.tasks, rest[0], "task"))
        company = params.get("company")
        return {
            "tasks": [t for t in self.tasks if company is None or company in t["company_ids"]],
            "active": "",
        }

    def post_tasks(self, rest, params, body):
        if not rest:
            if len(body["goal"]) < 80:
                raise BadRequestError(400, "goal is too short")
            return dict(self.add_task(**body))
        task = self.find(self.tasks, rest[0], "task")
        paused = body["action"] == "pause"
        if paused == task["paused"]:
            raise ConflictError(409, "nothing to do")
        task.update(paused=paused, status="paused" if paused else "running")
        return {"id": task["id"], "status": task["status"]}

    def patch_tasks(self, rest, params, body):
        task = self.find(self.tasks, rest[0], "task")
        task.update(body)
        return dict(task)

    def delete_tasks(self, rest, params, body):
        self.tasks.remove(self.find(self.tasks, rest[0], "task"))

    # Findings

    def get_findings(self, rest, params, body):
        if rest:
            return dict(self.find(self.findings, rest[0], "finding"))
        page, limit = params.pop("page"), params.pop("limit")
        found = [
            f for f in self.findings if all(f.get(key) == value for key, value in params.items())
        ]
        return {"items": found[(page - 1) * limit : page * limit], "total": len(found)}

    def patch_findings(self, rest, params, body):
        finding = self.find(self.findings, rest[0], "finding")
        finding.update(body)
        return dict(finding)

    def delete_findings(self, rest, params, body):
        self.findings.remove(self.find(self.findings, rest[0], "finding"))


@pytest.fixture
def artex(monkeypatch):
    server = FakeArtex()

    def request(self, method, path, **kwargs):
        return server.request(method, path, **kwargs)

    monkeypatch.setattr(ArtexClient, "request", request)
    return server


@pytest.fixture
def run(artex, capsys):
    """Run a module's main() and return its result."""

    def run_module(module, check=False, **options):
        arguments = {"url": "https://artex.example.com", "token": "token", **options}
        with (
            patch_module_args({**arguments, "_ansible_check_mode": check}),
            pytest.raises(SystemExit),
        ):
            module.main()
        return json.loads(capsys.readouterr().out)

    return run_module
