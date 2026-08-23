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
