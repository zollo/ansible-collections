# Copyright: (c) 2019-2022, VMware, Inc.
# Copyright: (c) 2026, Joe Zollo (@zollo)
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Documentation of the options from Get-MssqlSpec in module_utils/_Mssql.psm1."""


class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  sql_instance:
    description:
      - The SQL Server instance.
      - Such as V(localhost), V(sql01\\REPORTS) or V(sql01.example.com,1433).
      - The module connects from the Windows host where it runs.
    type: str
    default: localhost
  sql_username:
    description:
      - The login for SQL Server authentication.
      - Without it, the module uses Windows authentication with the account that runs the task.
    type: str
  sql_password:
    description:
      - The password of O(sql_username).
    type: str
  encrypt:
    description:
      - Whether to encrypt the connection.
    type: bool
    default: true
  trust_certificate:
    description:
      - Whether to accept a certificate of the server that the host does not trust.
      - SQL Server uses a self-signed certificate until you install another one. Trusting
        it leaves the connection open to an attacker in the middle, so only do that on the
        server itself or on a network that you trust.
    type: bool
    default: false
"""
