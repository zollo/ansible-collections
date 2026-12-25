# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.zollo.digicert.plugins.modules import certcentral_certificate


def test_file_changes_only_with_the_certificate(run, certcentral, tmp_path):
    dest = tmp_path / "www.pem"
    options = {"order_id": 5, "dest": str(dest), "mode": "0640"}
    assert run(certcentral_certificate, **options)["changed"]
    assert dest.read_bytes() == certcentral.certificate
    assert dest.stat().st_mode & 0o777 == 0o640
    assert not run(certcentral_certificate, **options)["changed"]

    certcentral.certificate = b"two"
    assert run(certcentral_certificate, **options)["changed"]
    assert dest.read_bytes() == b"two"
    assert run(certcentral_certificate, **{**options, "mode": "0600"})["changed"]


@pytest.mark.parametrize("exists", [False, True])
def test_check_mode_does_not_write(run, tmp_path, exists):
    dest = tmp_path / "www.pem"
    if exists:
        dest.write_bytes(b"old")
    options = {"order_id": 5, "dest": str(dest), "mode": "0640"}
    assert run(certcentral_certificate, check=True, **options)["changed"]
    assert dest.read_bytes() == b"old" if exists else not dest.exists()


@pytest.mark.parametrize(
    "options, path",
    [
        ({"order_id": 5}, "/certificate/download/order/5/format/pem_noroot"),
        ({"certificate_id": 7, "format": "p7b"}, "/certificate/7/download/format/p7b"),
    ],
)
def test_certificate_is_selected_by_order_or_id(run, certcentral, tmp_path, options, path):
    run(certcentral_certificate, dest=str(tmp_path / "file"), **options)
    assert certcentral.downloads == [path]


def test_bad_destination_fails_before_the_download(run, certcentral, tmp_path):
    for dest in (tmp_path, tmp_path / "missing" / "www.pem"):
        assert run(certcentral_certificate, order_id=5, dest=str(dest))["failed"]
    assert certcentral.downloads == []
