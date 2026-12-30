"""Reset the throwaway Windows Server whenever it hangs during a restart, until this script stops.

Windows sometimes hangs early in its start when the host is a virtual machine too, as on WSL and in
GitHub Actions. WinRM then does not answer, and nothing uses the disk. A reset helps, and the
restart that a test waits for then completes.
"""

from __future__ import annotations

import re
import subprocess
import time

from start import HERE, answers

INTERVAL = 15
HANG_TIME = 3 * 60

# Sends its argument to the monitor of QEMU, from inside the container.
CLIENT = """
import socket, sys, time
monitor = socket.socket(socket.AF_UNIX)
monitor.connect("/run/shm/monitor.sock")
time.sleep(0.5)
monitor.sendall(sys.argv[1].encode() + b"\\n")
time.sleep(1)
print(monitor.recv(65536).decode(errors="replace"))
"""


def monitor(command: str) -> str:
    """Send a command to the monitor of QEMU and return its output, or nothing when that fails."""
    result = subprocess.run(
        ["docker", "compose", "exec", "--no-TTY", "windows", "python3", "-c", CLIENT, command],
        cwd=HERE,
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    return result.stdout


def main() -> None:
    disk: list[str] = []
    since = time.monotonic()
    while True:
        time.sleep(INTERVAL)
        used = re.findall(r"(?:Read|Write): +(\d+)", monitor("info blockstats"))
        if not used or used != disk or answers():
            disk = used
            since = time.monotonic()
        elif time.monotonic() - since > HANG_TIME:
            print("Windows hangs. Resetting the server.", flush=True)
            monitor("system_reset")
            since = time.monotonic()


if __name__ == "__main__":
    main()
