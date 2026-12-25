# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Helpers shared by the company modules."""

from __future__ import annotations


def company_key(name: str) -> str:
    """Return the form of a company name that ARTEX compares, which ignores case and spacing."""
    return " ".join(name.lower().split())
