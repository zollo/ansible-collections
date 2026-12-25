# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Shared authentication for the zollo.artex modules."""

from __future__ import annotations

import contextlib
import traceback
import typing as t

from ansible.module_utils.basic import env_fallback, missing_required_lib

try:
    from artex_client import ArtexClient, ArtexError

    SDK_IMPORT_ERROR = None
except ImportError:
    SDK_IMPORT_ERROR = traceback.format_exc()

if t.TYPE_CHECKING:
    from ansible.module_utils.basic import AnsibleModule

SDK_URL = "https://github.com/zollo/artex-python/releases"

#: Pass to ``AnsibleModule(required_one_of=...)``.
AUTH_REQUIRED_ONE_OF = [("token", "password")]


def auth_argument_spec() -> dict[str, t.Any]:
    """Return the options documented in the ``zollo.artex.auth`` fragment."""
    return {
        "url": {"type": "str", "required": True, "fallback": (env_fallback, ["ARTEX_URL"])},
        "token": {"type": "str", "no_log": True, "fallback": (env_fallback, ["ARTEX_TOKEN"])},
        "username": {"type": "str", "default": "ARTEX"},
        "password": {"type": "str", "no_log": True, "fallback": (env_fallback, ["ARTEX_PASSWORD"])},
        "flavor": {
            "type": "str",
            "choices": ["official", "artex070"],
            "fallback": (env_fallback, ["ARTEX_FLAVOR"]),
        },
        "validate_certs": {"type": "bool", "default": True},
        "ca_path": {"type": "path"},
        "timeout": {"type": "int", "default": 30},
    }


@contextlib.contextmanager
def artex_client(module: AnsibleModule) -> t.Iterator[ArtexClient]:
    """Yield an authenticated client and turn SDK errors into module failures.

    A session opened with a password is closed on the way out.

    :param module: The running module, built with :func:`auth_argument_spec`.
    """
    if SDK_IMPORT_ERROR:
        module.fail_json(
            msg=missing_required_lib(
                "artex_client",
                reason="and must come from the collection's requirements.txt, not from PyPI",
                url=SDK_URL,
            ),
            exception=SDK_IMPORT_ERROR,
        )

    params = module.params
    try:
        client = ArtexClient(
            params["url"],
            token=params["token"],
            timeout=params["timeout"],
            verify=(params["ca_path"] or True) if params["validate_certs"] else False,
            flavor=params["flavor"],
        )
    except (ValueError, OSError) as exc:
        module.fail_json(msg=f"Invalid ARTEX connection options: {exc}")

    try:
        if params["token"]:
            yield client
            return
        client.login(params["username"], params["password"])
        try:
            yield client
        finally:
            # A failed logout must not hide the result of the task.
            with contextlib.suppress(ArtexError):
                client.logout()
    except ArtexError as exc:
        module.fail_json(
            msg=f"ARTEX request failed: {exc}",
            http_status=getattr(exc, "status", None),
        )
