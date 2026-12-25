"""Start the throwaway ARTEX server and write the configuration that the tests read.

Run it with the Python that has the SDK. Stop the server with "docker compose down --volumes" in
this directory.
"""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import time
from pathlib import Path

from artex_client import ArtexClient, ArtexError

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "integration_config.yml"
TIMEOUT = 120


def compose(*arguments: str) -> str:
    """Run Docker Compose on this directory and return its output."""
    command = ["docker", "compose", *arguments]
    return subprocess.run(command, cwd=HERE, check=True, stdout=subprocess.PIPE, text=True).stdout


def wait_until_ready(client: ArtexClient) -> None:
    """Return once the server answers."""
    deadline = time.monotonic() + TIMEOUT
    while True:
        try:
            client.auth_status()
            return
        except ArtexError:
            if time.monotonic() > deadline:
                raise
            time.sleep(2)


def main() -> None:
    compose("down", "--volumes")
    compose("up", "--detach")
    url = f"http://127.0.0.1:{os.environ.get('ARTEX_TEST_PORT', '17878')}"
    client = ArtexClient(url)
    wait_until_ready(client)

    token = re.search(r"Setup token for the /setup page: (\S+)", compose("logs", "artex"))
    if token is None:
        raise SystemExit("The server printed no setup token. See: docker compose logs artex")
    password = secrets.token_urlsafe(16)
    client.init_password(password, token.group(1))
    CONFIG.write_text(f"---\nartex_url: {url}\nartex_password: {password}\n")
    print(f"ARTEX runs at {url}. Its password is in {CONFIG}.")


if __name__ == "__main__":
    main()
