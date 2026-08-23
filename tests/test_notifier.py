import pytest
from pathlib import Path
from kestrel.ledger import Summary
from kestrel.signals import Decision, Position
from kestrel.notifier import (
    Notifier, ReportRow, format_report, format_change, CAPTION_LIMIT,
)

ROWS = [
    ReportRow("BTC/USD", "LONG", 64120.40, 2.14, "BULL", 80, 61940.0),
    ReportRow("ETH/USD", "STAY OUT", 3240.11, -0.42, "NEUTRAL", 35, None),
]
SUMMARY = Summary(total_pct=3.4, trades=6, wins=4, losses=2, open_symbols=["BTC/USD"])

def test_report_mentions_every_symbol():
    text = format_report(ROWS, SUMMARY, None)
    assert "BTC/USD" in text and "ETH/USD" in text

def test_report_fits_the_caption_limit():
    assert len(format_report(ROWS, SUMMARY, None)) <= CAPTION_LIMIT

def test_report_contains_no_em_dash():
    text = format_report(ROWS, SUMMARY, "scheduled 14:00, sent 15:22")
    assert "—" not in text and "–" not in text

def test_report_says_the_ledger_is_hypothetical():
    assert "hypothetical" in format_report(ROWS, SUMMARY, None).lower()

def test_late_note_is_shown_when_present():
    assert "15:22" in format_report(ROWS, SUMMARY, "scheduled 14:00, sent 15:22")

def test_empty_ledger_reads_as_no_trades_yet():
    empty = Summary(0.0, 0, 0, 0, [])
    assert "no closed trades yet" in format_report(ROWS, empty, None).lower()

def test_change_message_names_both_states():
    d = Decision("BUY", Position("LONG", 64120.0, 61940.0), "BULL", 80,
                 64120.0, 58.0, 1200.0, ["EMA cross up in a BULL regime"])
    text = format_change("BTC/USD", "STAY_OUT", d)
    assert "STAY OUT" in text and "BUY" in text
    assert "64,120" in text
    assert "—" not in text

class FakeTransport:
    def __init__(self, fail_times=0):
        self.fail_times = fail_times
        self.sent = []
    def __call__(self, method, payload, files=None):
        if len(self.sent) < self.fail_times:
            self.sent.append(("FAILED", method, payload))
            return False
        self.sent.append((method, payload, files))
        return True

def test_send_text_uses_send_message():
    t = FakeTransport()
    assert Notifier("tok", "42", transport=t).send_text("hello") is True
    assert t.sent[0][0] == "sendMessage"
    assert t.sent[0][1]["chat_id"] == "42"

def test_silent_flag_is_passed_through():
    t = FakeTransport()
    Notifier("tok", "42", transport=t).send_text("night", silent=True)
    assert t.sent[0][1]["disable_notification"] is True

def test_long_caption_is_split_into_photo_plus_message(tmp_path):
    png = tmp_path / "x.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    t = FakeTransport()
    Notifier("tok", "42", transport=t).send_photo(png, "y" * (CAPTION_LIMIT + 50))
    methods = [row[0] for row in t.sent]
    assert methods == ["sendPhoto", "sendMessage"]

def test_failed_send_is_queued_and_retried():
    t = FakeTransport(fail_times=1)
    n = Notifier("tok", "42", transport=t)
    assert n.send_text("first") is False
    assert n.flush_queue() == 1

def test_queue_drops_entries_older_than_six_hours():
    t = FakeTransport(fail_times=1)
    n = Notifier("tok", "42", transport=t)
    n.send_text("stale")
    n._queue[0]["queued_at"] -= 7 * 3600
    assert n.flush_queue() == 0
    assert n._queue == []

FAKE_TOKEN = "1234567890:AAF-fake-token-never-log-me"

def test_a_transport_failure_never_logs_the_bot_token(caplog, monkeypatch):
    """The token lives in the Telegram URL path, and str() of a requests or
    urllib3 error embeds that URL. Logging the exception message instead of its
    type would put the token in logs/kestrel.log."""
    import logging
    import requests
    from kestrel.notifier import _requests_transport

    def explode(*args, **kwargs):
        raise requests.exceptions.ConnectionError(
            f"HTTPSConnectionPool(host='api.telegram.org', port=443): "
            f"Max retries exceeded with url: /bot{FAKE_TOKEN}/sendMessage"
        )

    monkeypatch.setattr(requests, "post", explode)
    send = _requests_transport(FAKE_TOKEN)
    with caplog.at_level(logging.WARNING):
        assert send("sendMessage", {"chat_id": "42", "text": "hi"}) is False

    assert FAKE_TOKEN not in caplog.text
    assert "ConnectionError" in caplog.text     # the type is still reported

def test_the_overflow_message_carries_only_what_the_caption_dropped(tmp_path):
    """Re-sending the whole caption made the user read the first 1024
    characters twice."""
    png = tmp_path / "x.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    t = FakeTransport()
    caption = "A" * (CAPTION_LIMIT - 3) + "B" * 40
    Notifier("tok", "42", transport=t).send_photo(png, caption)

    photo, message = t.sent
    assert photo[1]["caption"] == "A" * (CAPTION_LIMIT - 3) + "..."
    assert message[1]["text"] == "B" * 40

def test_an_overflow_longer_than_a_message_is_chunked(tmp_path):
    """A caption long enough to overflow can be longer than Telegram's own
    4096 character ceiling, which would have failed the whole send."""
    from kestrel.notifier import TEXT_LIMIT

    png = tmp_path / "x.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    t = FakeTransport()
    caption = "A" * (CAPTION_LIMIT - 3) + "B" * (TEXT_LIMIT + 10)
    Notifier("tok", "42", transport=t).send_photo(png, caption)

    methods = [row[0] for row in t.sent]
    assert methods == ["sendPhoto", "sendMessage", "sendMessage"]
    for row in t.sent[1:]:
        assert len(row[1]["text"]) <= TEXT_LIMIT

def test_a_chunk_boundary_prefers_the_end_of_a_line():
    """The caption is HTML, so a cut inside a tag would be rejected outright."""
    from kestrel.notifier import _chunks

    text = "<b>one</b>\n<b>two</b>\n<b>three</b>"
    assert _chunks(text, 14) == ["<b>one</b>", "<b>two</b>", "<b>three</b>"]

def test_a_caption_that_fits_is_sent_as_one_photo(tmp_path):
    png = tmp_path / "x.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    t = FakeTransport()
    Notifier("tok", "42", transport=t).send_photo(png, "short")
    assert [row[0] for row in t.sent] == ["sendPhoto"]
