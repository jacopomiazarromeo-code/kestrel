"""Command line entry points. The bot token must never reach stdout, stderr or
a log line from any of them: it sits in the Telegram URL path, so anything that
prints an exception message or a traceback leaks it."""
import requests

from kestrel.__main__ import cmd_chat_id

FAKE_TOKEN = "1234567890:AAF-fake-token-never-print-me"


def test_chat_id_never_prints_the_token_when_telegram_is_unreachable(
        tmp_path, capsys, monkeypatch):
    (tmp_path / ".env").write_text(
        f"TELEGRAM_BOT_TOKEN={FAKE_TOKEN}\nTELEGRAM_CHAT_ID=1\n")

    def explode(*args, **kwargs):
        raise requests.exceptions.ConnectionError(
            f"HTTPSConnectionPool(host='api.telegram.org', port=443): "
            f"Max retries exceeded with url: /bot{FAKE_TOKEN}/getUpdates"
        )

    monkeypatch.setattr(requests, "get", explode)

    assert cmd_chat_id(tmp_path) == 1
    captured = capsys.readouterr()
    assert FAKE_TOKEN not in captured.out + captured.err
    assert "ConnectionError" in captured.err     # the type is still reported


def test_chat_id_says_so_when_nobody_has_messaged_the_bot(
        tmp_path, capsys, monkeypatch):
    (tmp_path / ".env").write_text(
        f"TELEGRAM_BOT_TOKEN={FAKE_TOKEN}\nTELEGRAM_CHAT_ID=1\n")

    class Response:
        def json(self):
            return {"ok": True, "result": []}

    monkeypatch.setattr(requests, "get", lambda *a, **k: Response())

    assert cmd_chat_id(tmp_path) == 1
    assert "No messages yet" in capsys.readouterr().out
