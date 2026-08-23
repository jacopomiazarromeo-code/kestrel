"""The launchd LaunchAgent that starts Kestrel at every login.

A LaunchAgent, not a LaunchDaemon: it runs as the user, with the user's network
access, which is what a personal tool wants. A daemon would run as root before
login and gain nothing.

Secrets never enter the plist. The process reads .env from its working directory.
"""
from __future__ import annotations
import os
import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "com.kestrel.bot"


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def interpreter(root: Path) -> str:
    """The Python that launchd should run Kestrel with.

    sys.executable is whatever happened to run `install`, which for a
    double-click of Kestrel.command is the system python3. That interpreter has
    no ccxt, so the plist it wrote would crash-loop under KeepAlive at every
    login while `install` itself reported success. This project's dependencies
    live in ROOT/.venv, so that interpreter is preferred whenever it exists.
    """
    venv = root / ".venv" / "bin" / "python"
    if venv.exists():
        return str(venv)
    return sys.executable


def render_plist(root: Path, python: str) -> str:
    payload = {
        "Label": LABEL,
        "ProgramArguments": [python, "-m", "kestrel", "run"],
        "WorkingDirectory": str(root),
        "RunAtLoad": True,
        "KeepAlive": True,
        "ProcessType": "Background",
        "StandardOutPath": str(root / "logs" / "launchd.out.log"),
        "StandardErrorPath": str(root / "logs" / "launchd.err.log"),
    }
    return plistlib.dumps(payload).decode()


def install(root: Path) -> int:
    target = plist_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    target.write_text(render_plist(root, interpreter(root)))

    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"],
                   capture_output=True)          # ignore "not loaded"
    result = subprocess.run(["launchctl", "bootstrap", domain, str(target)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(f"launchctl bootstrap failed: {result.stderr.strip()}")
        return 1
    print(f"Installed {LABEL}. Kestrel will start at every login.")
    return 0


def uninstall(root: Path) -> int:
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"],
                   capture_output=True)
    target = plist_path()
    if target.exists():
        target.unlink()
    print(f"Removed {LABEL}. Kestrel will no longer start at login.")
    print("Your history was left alone. Remove it by hand if you want it gone:")
    print(f"  {root / 'state.json'}")
    print(f"  {root / 'ledger.jsonl'}")
    print(f"  {root / 'logs'}")
    return 0
