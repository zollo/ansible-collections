# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Shared authentication for the zollo.digicert modules."""

from __future__ import annotations

import contextlib
import ssl
import traceback
import typing as t

from ansible.module_utils.basic import env_fallback, missing_required_lib

try:
    from digicert import (
        CertCentralClient,
        DigiCertError,
        PrivateCAClient,
        TrustLifecycleClient,
    )

    SDK_IMPORT_ERROR = None
except ImportError:
    SDK_IMPORT_ERROR = traceback.format_exc()

if t.TYPE_CHECKING:
    from ansible.module_utils.basic import AnsibleModule

SDK_URL = "https://github.com/zollo/digicert-python/releases"

#: Pass to ``AnsibleModule`` in the Private CA and Trust Lifecycle Manager modules.
ONE_REQUIRED_ONE_OF = [("api_key", "client_cert")]
ONE_REQUIRED_BY = {"client_key": "client_cert"}


def _common_spec(product: str) -> dict[str, t.Any]:
    """Return the options every product takes.

    :param product: Product part of the environment variable names, such as ``TLM``.
    """
    return {
        "api_key": {
            "type": "str",
            "no_log": True,
            "fallback": (env_fallback, [f"DIGICERT_{product}_API_KEY", "DIGICERT_API_KEY"]),
        },
        "base_url": {"type": "str", "fallback": (env_fallback, [f"DIGICERT_{product}_BASE_URL"])},
        "timeout": {"type": "int", "default": 30},
        "max_retries": {"type": "int", "default": 2},
    }


def _one_spec(product: str) -> dict[str, t.Any]:
    """Return the options of a DigiCert ONE product."""
    return {
        **_common_spec(product),
        "client_cert": {"type": "path"},
        "client_key": {"type": "path", "no_log": False},
        "validate_certs": {"type": "bool", "default": True},
        "ca_path": {"type": "path"},
    }


def certcentral_argument_spec() -> dict[str, t.Any]:
    """Return the options of the ``auth`` and ``auth.certcentral`` fragments."""
    spec = _common_spec("CERTCENTRAL")
    spec["api_key"]["required"] = True
    spec["region"] = {"type": "str", "choices": ["us", "eu"], "default": "us"}
    return spec


def private_ca_argument_spec() -> dict[str, t.Any]:
    """Return the options of the ``auth`` and ``auth.one`` fragments, for Private CA."""
    return _one_spec("PRIVATE_CA")


def trust_lifecycle_argument_spec() -> dict[str, t.Any]:
    """Return the options of the ``auth`` and ``auth.one`` fragments, for Trust Lifecycle."""
    return _one_spec("TLM")


@contextlib.contextmanager
def _open(module: AnsibleModule, connect: t.Callable[[], t.Any]) -> t.Iterator[t.Any]:
    """Yield the client that ``connect`` builds and turn SDK errors into module failures."""
    if SDK_IMPORT_ERROR:
        module.fail_json(
            msg=missing_required_lib(
                "digicert",
                reason="and must come from the collection's requirements.txt",
                url=SDK_URL,
            ),
            exception=SDK_IMPORT_ERROR,
        )
    try:
        client = connect()
    except (DigiCertError, OSError) as exc:
        module.fail_json(msg=f"Invalid DigiCert connection options: {exc}")

    try:
        with client:
            yield client
    except DigiCertError as exc:
        module.fail_json(
            msg=f"DigiCert request failed: {exc}",
            http_status=getattr(exc, "status_code", None),
        )


def _common_options(params: dict[str, t.Any]) -> dict[str, t.Any]:
    return {key: params[key] for key in ("api_key", "base_url", "timeout", "max_retries")}


def _one_options(params: dict[str, t.Any]) -> dict[str, t.Any]:
    cert = params["client_cert"]
    if cert and params["client_key"]:
        cert = (cert, params["client_key"])
    verify: bool | ssl.SSLContext = params["validate_certs"]
    if verify and params["ca_path"]:
        verify = ssl.create_default_context(cafile=params["ca_path"])
    return {**_common_options(params), "cert": cert, "verify": verify}


def certcentral_client(module: AnsibleModule) -> t.ContextManager[CertCentralClient]:
    """Open a CertCentral client; use it in a ``with`` statement."""
    params = module.params
    return _open(
        module, lambda: CertCentralClient(region=params["region"], **_common_options(params))
    )


def private_ca_client(module: AnsibleModule) -> t.ContextManager[PrivateCAClient]:
    """Open a Private CA client; use it in a ``with`` statement."""
    return _open(module, lambda: PrivateCAClient(**_one_options(module.params)))


def trust_lifecycle_client(module: AnsibleModule) -> t.ContextManager[TrustLifecycleClient]:
    """Open a Trust Lifecycle Manager client; use it in a ``with`` statement."""
    return _open(module, lambda: TrustLifecycleClient(**_one_options(module.params)))
