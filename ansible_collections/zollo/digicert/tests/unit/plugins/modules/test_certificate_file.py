# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Tests of the modules that keep a certificate file valid, with certificates made on the spot."""

from __future__ import annotations

import base64
import datetime
import ipaddress

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from digicert._http import HTTPClient

from ansible_collections.zollo.digicert.plugins.modules import (
    private_ca_certificate,
    trust_lifecycle_certificate,
)

KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())
NAME = "app.example.com"
PEM = serialization.Encoding.PEM


def subject(name):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])


def make_csr(key=KEY):
    request = x509.CertificateSigningRequestBuilder().subject_name(subject(NAME))
    return request.sign(key, hashes.SHA256()).public_bytes(PEM).decode()


def make_certificate(serial, days=90, dns_names=(NAME,), addresses=(), key=KEY, name=NAME):
    now = datetime.datetime.now(datetime.UTC)
    names = [
        *(x509.DNSName(dns_name) for dns_name in dns_names),
        *(x509.IPAddress(ipaddress.ip_address(address)) for address in addresses),
    ]
    return (
        x509.CertificateBuilder()
        .subject_name(subject(name))
        .issuer_name(subject("Test CA"))
        .public_key(key.public_key())
        .serial_number(serial)
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=days, hours=1))
        .add_extension(x509.SubjectAlternativeName(names), critical=False)
        .sign(OTHER_KEY, hashes.SHA256())
    )


def as_pem(certificate):
    return certificate.public_bytes(PEM).decode()


CA = make_certificate(1, name="Test CA")


class FakeAuthority:
    """Issues certificates the way Private CA and Trust Lifecycle Manager do."""

    def __init__(self):
        self.key = KEY
        self.revoked = {}
        self.issued = []
        self.writes = []
        self.pending = False
        self.encode = as_pem

    def issue(self, days, names):
        certificate = make_certificate(
            0xABC + len(self.issued),
            days or 90,
            names.get("dns_names", [NAME]),
            names.get("ip_addresses", []),
            self.key,
        )
        self.issued.append(certificate)
        return certificate, f"0{certificate.serial_number:X}"

    def request(self, client, method, path, *, params=None, json=None, **kwargs):
        if method != "GET":
            self.writes.append((method, path, json))
        params, body = params or {}, json or {}
        if path in ("/certificate", "/v1/certificate-search") and method == "GET":
            serial = params["serial_number"]
            known = [f"0{certificate.serial_number:X}" for certificate in self.issued]
            if serial not in known:
                return {"items": []}
            revoked = self.revoked.get(serial, False)
            return {"items": [self.record(serial, revoked)]}
        if path == "/certificate":
            certificate, serial = self.issue(
                body.get("validity", {}).get("duration_value"),
                body.get("extensions", {}).get("san", {}),
            )
            chain = [{"blob": self.encode(CA)}]
            return {"id": f"id-{serial}", "blob": self.encode(certificate), "chain": chain}
        if path.startswith("/certificate/id-"):
            serial = path.split("/")[2].removeprefix("id-")
            if method == "PUT":
                self.revoked[serial] = body["revoked"]
                return None
            return self.record(serial, self.revoked.get(serial, False))
        if path.endswith("/revoke"):
            hold = body["revocation_reason"] == "certificate_hold"
            self.revoked[path.split("/")[3]] = "suspended" if hold else "revoked"
            return None
        if self.pending and not path.startswith("/v1/certificate-pickup/"):
            return {"request_id": "request-1"}
        certificate, serial = self.issue(
            body.get("validity", {}).get("duration"),
            body.get("attributes", {}).get("extensions", {}).get("san", {}),
        )
        return {"serial_number": serial, "certificate": as_pem(certificate) + as_pem(CA)}

    @staticmethod
    def record(serial, revoked):
        status = revoked if isinstance(revoked, str) else "revoked" if revoked else "issued"
        return {"id": f"id-{serial}", "status": status, "revocation": {"revoked": bool(revoked)}}


@pytest.fixture
def authority(monkeypatch):
    fake = FakeAuthority()

    def request(self, method, path, **kwargs):
        return fake.request(self, method, path, **kwargs)

    monkeypatch.setattr(HTTPClient, "request", request)
    return fake


@pytest.fixture(params=["private_ca", "trust_lifecycle"])
def ensure(request, authority, run, tmp_path):
    """Run one of the modules with the options that make sure of a certificate."""
    module, options = {
        "private_ca": (private_ca_certificate, {"issuer_id": "ca", "template_id": "template"}),
        "trust_lifecycle": (
            trust_lifecycle_certificate,
            {"profile_id": "profile", "seat_id": "seat"},
        ),
    }[request.param]
    options |= {"csr": make_csr(), "dest": str(tmp_path / "app.pem"), "dns_names": [NAME]}

    def ensure_certificate(check=False, **changes):
        return run(module, check=check, **{**options, **changes})

    ensure_certificate.dest = tmp_path / "app.pem"
    return ensure_certificate


def test_certificate_is_issued_once(ensure, authority):
    checked = ensure(check=True)
    assert checked["changed"] and checked["reason"] == "missing"
    assert authority.writes == [] and not ensure.dest.exists()

    first = ensure(mode="0640")
    assert first["changed"] and first["serial_number"] == "0ABC"
    assert ensure.dest.read_text() == as_pem(authority.issued[0]) + as_pem(CA)
    assert ensure.dest.stat().st_mode & 0o777 == 0o640

    second = ensure(mode="0640")
    assert not second["changed"] and second["reason"] is None
    assert second["serial_number"] == "0ABC" and "warnings" not in second
    assert len(authority.issued) == 1
    assert ensure(mode="0600")["changed"] and len(authority.issued) == 1


@pytest.mark.parametrize(
    "stored, changes, reason",
    [
        ({"days": 9}, {}, "expiring"),
        ({"days": 12}, {}, None),
        ({"days": 12}, {"renew_days": 30}, "expiring"),
        ({"key": OTHER_KEY}, {}, "key"),
        ({"dns_names": ["old.example.com"]}, {}, "names"),
        ({"dns_names": [NAME.upper(), "more.example.com"]}, {}, None),
        ({}, {"common_name": "other.example.com"}, "names"),
        ({}, {"ip_addresses": ["2001:DB8::1"]}, "names"),
        ({"addresses": ["2001:db8::1"]}, {"ip_addresses": ["2001:DB8:0::1"]}, None),
    ],
)
def test_certificate_is_replaced_when_it_no_longer_fits(ensure, authority, stored, changes, reason):
    certificate = make_certificate(0xDEF, **stored)
    authority.issued.append(certificate)
    ensure.dest.write_text(as_pem(certificate))
    result = ensure(**changes)
    assert (result["reason"], result["changed"]) == (reason, reason is not None)
    assert len(authority.issued) == (1 if reason is None else 2)


def test_revoked_and_unreadable_certificates_are_replaced(ensure, authority):
    ensure()
    authority.revoked["0ABC"] = True
    assert ensure()["reason"] == "revoked"
    ensure.dest.write_text("not a certificate")
    assert ensure()["reason"] == "unreadable"


def test_unknown_certificate_is_kept_with_a_warning(ensure, authority):
    ensure.dest.write_text(as_pem(make_certificate(0xDEF)))
    result = ensure()
    assert not result["changed"] and "does not know" in str(result["warnings"])
    assert authority.issued == []


def test_answer_for_another_key_is_not_written(ensure, authority):
    authority.key = OTHER_KEY
    assert "for another key" in ensure()["msg"]
    assert not ensure.dest.exists()


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"csr": "nonsense"}, "Invalid csr"),
        ({"ip_addresses": ["300.1.1.1"]}, "Invalid csr or ip_addresses"),
        ({"validity_days": 10}, "renew_days must be less than validity_days"),
        ({"dest": "/missing/app.pem"}, "does not exist"),
    ],
)
def test_bad_options_fail_before_anything_is_issued(ensure, authority, changes, message):
    assert message in ensure(**changes)["msg"]
    assert authority.writes == []


@pytest.mark.parametrize("encoding", ["pem", "base64", "bytes"])
def test_private_ca_answer_can_be_encoded_in_any_way(run, authority, tmp_path, encoding):
    der = serialization.Encoding.DER
    authority.encode = {
        "pem": as_pem,
        "base64": lambda cert: base64.b64encode(cert.public_bytes(der)).decode(),
        "bytes": lambda cert: list(cert.public_bytes(der)),
    }[encoding]
    options = {"issuer_id": "ca", "template_id": "template", "csr": make_csr()}
    dest = tmp_path / "app.pem"
    result = run(private_ca_certificate, dest=str(dest), include_chain=False, **options)
    assert result["certificate_id"] == "id-0ABC"
    assert dest.read_text() == as_pem(authority.issued[0])


def test_private_ca_request(run, authority, tmp_path):
    run(
        private_ca_certificate,
        issuer_id="ca",
        template_id="template",
        csr=make_csr(),
        dest=str(tmp_path / "app.pem"),
        common_name=NAME,
        dns_names=[NAME],
        ip_addresses=["192.0.2.1"],
        subject={"organization_name": "Example"},
        validity_days=60,
    )
    assert authority.writes[0][2] == {
        "issuer": {"id": "ca"},
        "template_id": "template",
        "csr": authority.writes[0][2]["csr"],
        "validity": {"duration_unit": "days", "duration_value": 60},
        "subject": {"organization_name": "Example", "common_name": NAME},
        "extensions": {"san": {"dns_names": [NAME], "ip_addresses": ["192.0.2.1"]}},
    }


def test_trust_lifecycle_renews_an_expiring_certificate(run, authority, tmp_path):
    options = {"profile_id": "p", "seat_id": "s", "csr": make_csr()}
    options["dest"] = str(tmp_path / "app.pem")
    run(trust_lifecycle_certificate, **options, validity_days=20)
    assert authority.writes[-1][1] == "/v1/certificate"
    assert run(trust_lifecycle_certificate, **options, renew_days=30)["changed"]
    assert authority.writes[-1][1] == "/v1/certificate/0ABC/renew"


def test_trust_lifecycle_picks_up_an_approved_request(run, authority, tmp_path):
    options = {"profile_id": "p", "seat_id": "s", "csr": make_csr()}
    options["dest"] = str(tmp_path / "app.pem")
    authority.pending = True
    waiting = run(trust_lifecycle_certificate, **options)
    assert waiting["failed"] and waiting["request_id"] == "request-1"
    assert run(trust_lifecycle_certificate, **options, request_id="request-1")["changed"]
    assert authority.writes[-1][1] == "/v1/certificate-pickup/request-1"


@pytest.mark.parametrize(
    "module, options",
    [
        (private_ca_certificate, {"certificate_id": "id-0ABC"}),
        (trust_lifecycle_certificate, {"serial_number": "0ABC"}),
        (
            trust_lifecycle_certificate,
            {"serial_number": "0ABC", "revocation_reason": "certificate_hold"},
        ),
    ],
)
def test_revoke_is_idempotent(run, authority, module, options):
    authority.issue(90, {})
    options = {**options, "state": "revoked"}
    assert run(module, check=True, **options)["changed"]
    assert authority.writes == []
    assert run(module, **options)["changed"]
    assert not run(module, **options)["changed"]


def test_suspended_certificate_can_still_be_revoked(run, authority):
    authority.issue(90, {})
    options = {"serial_number": "0ABC", "state": "revoked"}
    run(trust_lifecycle_certificate, **options, revocation_reason="certificate_hold")
    assert run(trust_lifecycle_certificate, **options)["changed"]
