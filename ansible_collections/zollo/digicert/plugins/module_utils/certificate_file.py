# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Keep a certificate file valid, for the modules whose API issues certificates directly."""

from __future__ import annotations

import base64
import datetime
import ipaddress
import os
import tempfile
import traceback
import typing as t

from ansible.module_utils.basic import missing_required_lib

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.x509.oid import NameOID

    CRYPTOGRAPHY_IMPORT_ERROR = None
except ImportError:
    CRYPTOGRAPHY_IMPORT_ERROR = traceback.format_exc()

if t.TYPE_CHECKING:
    from ansible.module_utils.basic import AnsibleModule

#: Pass to ``AnsibleModule(required_if=...)``, with what the module itself needs.
FILE_REQUIRED = ("dest", "csr")


def certificate_file_argument_spec() -> dict[str, t.Any]:
    """Return the options documented in the ``zollo.digicert.certificate_file`` fragment."""
    return {
        "state": {"type": "str", "choices": ["present", "revoked"], "default": "present"},
        "dest": {"type": "path"},
        "csr": {"type": "str"},
        "common_name": {"type": "str"},
        "dns_names": {"type": "list", "elements": "str", "default": []},
        "ip_addresses": {"type": "list", "elements": "str", "default": []},
        "subject": {"type": "dict", "default": {}},
        "validity_days": {"type": "int"},
        "renew_days": {"type": "int", "default": 10},
        "include_chain": {"type": "bool", "default": True},
    }


class Issued(t.NamedTuple):
    """An answer of DigiCert that holds a certificate."""

    #: The certificate first, then its chain. PEM text, Base64 of DER, or a list of bytes.
    certificates: list[t.Any]
    #: Added to the result of the module.
    result: dict[str, t.Any]


class Record(t.NamedTuple):
    """What DigiCert knows about the certificate in the file."""

    revoked: bool
    #: Added to the result of the module.
    result: dict[str, t.Any]


def check_destination(module: AnsibleModule, dest: str) -> None:
    """Fail when the file cannot be written, before anything is asked of DigiCert."""
    if os.path.isdir(dest):
        module.fail_json(msg=f"dest must be a file, but {dest} is a directory.")
    if not os.path.isdir(os.path.dirname(os.path.abspath(dest))):
        module.fail_json(msg=f"The directory of {dest} does not exist.")


def write_file(module: AnsibleModule, dest: str, content: bytes) -> bool:
    """Write the file if its content differs, and return whether it did."""
    if os.path.exists(dest):
        with open(dest, "rb") as handle:
            if handle.read() == content:
                return False
    if not module.check_mode:
        descriptor, temporary = tempfile.mkstemp(dir=module.tmpdir)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
        module.atomic_move(temporary, dest, unsafe_writes=module.params["unsafe_writes"])
    return True


def apply_attributes(module: AnsibleModule, dest: str, changed: bool) -> bool:
    """Set the owner, group and mode of the file, and return whether anything changed."""
    if not os.path.exists(dest):
        return changed
    return module.set_fs_attributes_if_different(
        module.load_file_common_arguments(module.params), changed
    )


def to_pem(value: t.Any) -> str:
    """Return a certificate in PEM format, whichever way the API encodes it."""
    if isinstance(value, list):
        value = bytes(value)
    elif isinstance(value, str) and not value.lstrip().startswith("-----BEGIN"):
        value = base64.b64decode(value)
    data = value.encode() if isinstance(value, str) else value
    if data.lstrip().startswith(b"-----BEGIN"):
        return data.decode().strip() + "\n"
    certificate = x509.load_der_x509_certificate(data)
    return certificate.public_bytes(serialization.Encoding.PEM).decode()


def serial_number(certificate: x509.Certificate) -> str:
    """Return the serial number the way DigiCert writes it, as whole bytes in upper case."""
    digits = f"{certificate.serial_number:X}"
    return digits.zfill(len(digits) + len(digits) % 2)


def _public_key(owner: x509.Certificate | x509.CertificateSigningRequest) -> bytes:
    return owner.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )


def _has_names(certificate: x509.Certificate, params: dict[str, t.Any]) -> bool:
    """Return whether the certificate holds the requested names."""
    common_names = {
        attribute.value
        for attribute in certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    }
    if params["common_name"] and params["common_name"] not in common_names:
        return False
    try:
        names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return not params["dns_names"] and not params["ip_addresses"]
    dns_names = {name.lower() for name in names.get_values_for_type(x509.DNSName)}
    addresses = set(names.get_values_for_type(x509.IPAddress))
    return {name.lower() for name in params["dns_names"]} <= dns_names and {
        ipaddress.ip_address(address) for address in params["ip_addresses"]
    } <= addresses


def _days_left(certificate: x509.Certificate) -> float:
    left = certificate.not_valid_after_utc - datetime.datetime.now(datetime.UTC)
    return left / datetime.timedelta(days=1)


def _describe(certificate: x509.Certificate) -> dict[str, t.Any]:
    return {
        "serial_number": serial_number(certificate),
        "valid_to": certificate.not_valid_after_utc.isoformat(),
    }


def ensure_certificate(
    module: AnsibleModule,
    look_up: t.Callable[[str], Record | None],
    issue: t.Callable[[str, str | None], Issued],
) -> dict[str, t.Any]:
    """Make sure that ``dest`` holds a valid certificate for ``csr``.

    :param look_up: Returns what DigiCert knows about a serial number, or None.
    :param issue: Gets a certificate. Its arguments are the reason and, when the certificate in the
        file expires, its serial number.
    :return: The result of the module.
    """
    params = module.params
    dest = params["dest"]
    if CRYPTOGRAPHY_IMPORT_ERROR:
        module.fail_json(
            msg=missing_required_lib("cryptography"), exception=CRYPTOGRAPHY_IMPORT_ERROR
        )
    if params["validity_days"] is not None and params["validity_days"] <= params["renew_days"]:
        module.fail_json(
            msg="renew_days must be less than validity_days, or each run replaces the certificate."
        )
    check_destination(module, dest)
    try:
        request = x509.load_pem_x509_csr(params["csr"].encode())
        for address in params["ip_addresses"]:
            ipaddress.ip_address(address)
    except ValueError as exc:
        module.fail_json(msg=f"Invalid csr or ip_addresses: {exc}")

    reason, current, record = None, None, None
    if not os.path.exists(dest):
        reason = "missing"
    else:
        with open(dest, "rb") as handle:
            content = handle.read()
        try:
            current = x509.load_pem_x509_certificate(content)
        except ValueError:
            reason = "unreadable"
    if current:
        record = look_up(serial_number(current))
        if record is None:
            module.warn(f"DigiCert does not know the certificate in {dest}, so it may be revoked.")
        if _public_key(current) != _public_key(request):
            reason = "key"
        elif not _has_names(current, params):
            reason = "names"
        elif record and record.revoked:
            reason = "revoked"
        elif _days_left(current) <= params["renew_days"]:
            reason = "expiring"

    result: dict[str, t.Any] = {"dest": dest, "reason": reason}
    before = _describe(current) if current else {}
    if reason is None:
        changed = apply_attributes(module, dest, False)
        return {**result, **before, **(record.result if record else {}), "changed": changed}
    result["changed"] = True
    if module.check_mode:
        return {**result, "diff": {"before": before, "after": {"reason": reason}}}

    issued = issue(reason, before.get("serial_number") if reason == "expiring" else None)
    try:
        chain = [to_pem(value) for value in issued.certificates]
        new = x509.load_pem_x509_certificate(chain[0].encode())
    except (ValueError, IndexError) as exc:
        module.fail_json(msg=f"DigiCert returned no readable certificate: {exc}", **issued.result)
    if _public_key(new) != _public_key(request):
        module.fail_json(msg="DigiCert returned a certificate for another key.", **issued.result)
    write_file(module, dest, "".join(dict.fromkeys(chain)).encode())
    apply_attributes(module, dest, True)
    if _days_left(new) <= params["renew_days"]:
        module.warn(
            f"The new certificate expires within renew_days ({params['renew_days']}), so the next "
            "run replaces it again. Lower renew_days."
        )
    if not _has_names(new, params):
        module.warn(
            "The new certificate lacks a requested name, so the next run replaces it again. Check "
            "what the template or profile allows."
        )
    after = _describe(new)
    return {**result, **after, **issued.result, "diff": {"before": before, "after": after}}


def requested_subject(params: dict[str, t.Any]) -> dict[str, t.Any]:
    """Return the subject to ask for."""
    subject = dict(params["subject"])
    if params["common_name"]:
        subject["common_name"] = params["common_name"]
    return subject


def requested_extensions(params: dict[str, t.Any]) -> dict[str, t.Any]:
    """Return the extensions to ask for."""
    names = {key: params[key] for key in ("dns_names", "ip_addresses") if params[key]}
    return {"san": names} if names else {}
