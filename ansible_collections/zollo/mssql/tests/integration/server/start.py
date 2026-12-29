"""Start the throwaway servers and write the inventory that the tests read.

The first start takes about 15 minutes. Stop the server with "docker compose down --volumes" in this
directory.
"""

from __future__ import annotations

import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
INVENTORY = HERE.parent / "inventory.winrm"
PORT = os.environ.get("WINDOWS_TEST_PORT", "15975")
TIMEOUT = 60 * 60
SETTLE_TIME = 3 * 60


def compose(*arguments: str, password: str = "") -> None:
    """Run Docker Compose on this directory."""
    environment = {**os.environ, "WINDOWS_PASSWORD": password}
    subprocess.run(["docker", "compose", *arguments], cwd=HERE, check=True, env=environment)


def answers() -> bool:
    """Return whether WinRM answers. An error counts, because the request has no login."""
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/wsman", data=b"", method="POST")
    try:
        urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False
    return True


def wait_until_ready() -> None:
    """Return once WinRM has answered for a while. Windows restarts it during the first start."""
    deadline = time.monotonic() + TIMEOUT
    ready_since = None
    while time.monotonic() < deadline:
        if not answers():
            ready_since = None
        elif ready_since is None:
            ready_since = time.monotonic()
        elif time.monotonic() - ready_since > SETTLE_TIME:
            return
        time.sleep(5)
    raise SystemExit("WinRM does not answer. Look at the screen: http://127.0.0.1:8026")


def main() -> None:
    compose("down", "--volumes")
    password = f"Aa1-{secrets.token_urlsafe(16)}"
    compose("up", "--detach", password=password)
    wait_until_ready()
    command = ["docker", "compose", "exec", "replica", "hostname", "--ip-address"]
    replica = subprocess.run(
        command, cwd=HERE, check=True, capture_output=True, text=True
    ).stdout.strip()
    INVENTORY.touch(mode=0o600)
    INVENTORY.write_text(
        f"""[windows]
server ansible_host=127.0.0.1 ansible_port={PORT}

[windows:vars]
ansible_connection=winrm
ansible_winrm_scheme=http
ansible_winrm_transport=ntlm
ansible_user=ansible
ansible_password={password}
replica_address={replica}

[testhost:children]
windows
"""
    )
    print(f"Windows Server runs. Its address and password are in {INVENTORY}.")


if __name__ == "__main__":
    main()
