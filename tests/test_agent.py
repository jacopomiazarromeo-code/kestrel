import plistlib
from pathlib import Path
from kestrel.agent import LABEL, render_plist, plist_path

def test_label_is_stable():
    assert LABEL == "com.kestrel.bot"

def test_plist_lives_in_launch_agents_not_daemons():
    p = str(plist_path())
    assert "LaunchAgents" in p
    assert "LaunchDaemons" not in p

def test_plist_is_valid_and_runs_at_load_and_keeps_alive(tmp_path):
    data = plistlib.loads(render_plist(tmp_path, "/usr/bin/python3").encode())
    assert data["Label"] == LABEL
    assert data["RunAtLoad"] is True
    assert data["KeepAlive"] is True

def test_plist_invokes_the_run_subcommand(tmp_path):
    data = plistlib.loads(render_plist(tmp_path, "/usr/bin/python3").encode())
    assert data["ProgramArguments"] == ["/usr/bin/python3", "-m", "kestrel", "run"]
    assert data["WorkingDirectory"] == str(tmp_path)

def test_plist_redirects_output_into_logs(tmp_path):
    data = plistlib.loads(render_plist(tmp_path, "/usr/bin/python3").encode())
    assert data["StandardOutPath"].endswith("logs/launchd.out.log")
    assert data["StandardErrorPath"].endswith("logs/launchd.err.log")

def test_plist_carries_no_secrets(tmp_path):
    text = render_plist(tmp_path, "/usr/bin/python3")
    assert "TELEGRAM" not in text
    assert "token" not in text.lower()

def test_the_venv_interpreter_is_preferred_over_the_one_that_ran_install(tmp_path):
    """The plist must name the interpreter that has the dependencies. The one
    running `install` is whatever the user double-clicked with, typically the
    system python3, which has no ccxt."""
    from kestrel.agent import interpreter

    venv_python = tmp_path / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("#!/bin/sh\n")
    assert interpreter(tmp_path) == str(venv_python)

def test_without_a_venv_the_running_interpreter_is_used(tmp_path):
    import sys
    from kestrel.agent import interpreter

    assert interpreter(tmp_path) == sys.executable

def test_install_writes_the_venv_interpreter_into_the_plist(tmp_path, monkeypatch):
    import subprocess
    from kestrel import agent

    venv_python = tmp_path / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("#!/bin/sh\n")
    target = tmp_path / "com.kestrel.bot.plist"
    monkeypatch.setattr(agent, "plist_path", lambda: target)
    monkeypatch.setattr(
        agent.subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(a[0], 0, "", ""),
    )

    assert agent.install(tmp_path) == 0
    data = plistlib.loads(target.read_bytes())
    assert data["ProgramArguments"][0] == str(venv_python)

def test_the_interpreter_this_checkout_would_install_can_import_ccxt():
    """The defect this catches: a plist naming an interpreter without the
    dependencies installs cleanly and then crash-loops under launchd."""
    import subprocess
    from kestrel.agent import interpreter

    root = Path(__file__).resolve().parent.parent
    python = interpreter(root)
    result = subprocess.run([python, "-c", "import ccxt"], capture_output=True)
    assert result.returncode == 0, (
        f"{python} cannot import ccxt, so the installed agent would crash-loop. "
        f"{result.stderr.decode()[:200]}"
    )
