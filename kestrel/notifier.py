"""Telegram delivery and message formatting.

Every visible string here is plain and functional, and contains no em-dash: the
character is banned across this project's output.
"""
from __future__ import annotations
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from kestrel.ledger import Summary
from kestrel.signals import Decision

log = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"
CAPTION_LIMIT = 1024
TEXT_LIMIT = 4096         # Telegram's own ceiling for a text message
QUEUE_MAX_AGE_SECONDS = 6 * 3600

GLYPH = {"LONG": "▲", "BUY": "▲", "SELL": "▼",
         "HOLD": "▲", "STAY OUT": "○", "STAY_OUT": "○"}


@dataclass(frozen=True)
class ReportRow:
    symbol: str
    action: str
    price: float
    change_pct: float
    regime: str
    confidence: int
    stop: float | None


def _pretty(action: str) -> str:
    return action.replace("_", " ")


def format_report(rows: list[ReportRow], summary: Summary, late_note: str | None) -> str:
    lines: list[str] = ["<b>Kestrel</b>"]
    if late_note:
        lines.append(f"late: {late_note}")
    lines.append("")

    for row in rows:
        action = _pretty(row.action)
        lines.append(
            f"{GLYPH.get(action, '')} <b>{row.symbol}</b>  {action}  conf {row.confidence}"
        )
        stop_text = f"  stop ${row.stop:,.0f}" if row.stop is not None else ""
        lines.append(
            f"${row.price:,.2f}  {row.change_pct:+.2f}% 24h  {row.regime}{stop_text}"
        )
        lines.append("")

    if summary.trades == 0:
        lines.append("Paper ledger: no closed trades yet.")
    else:
        lines.append(
            f"Paper ledger: {summary.total_pct:+.1f}% over {summary.trades} trades, "
            f"{summary.wins} green {summary.losses} red."
        )
    lines.append("Hypothetical, no fees or slippage. Not advice.")
    return "\n".join(lines)


def format_change(symbol: str, previous: str, decision: Decision) -> str:
    reason = decision.reasons[0] if decision.reasons else "rules changed"
    stop = (
        f"\nStop ${decision.position.stop_price:,.0f}."
        if decision.position.stop_price is not None
        else ""
    )
    return (
        f"⚡ <b>{symbol}</b>  {_pretty(previous)} to {_pretty(decision.action)} "
        f"at ${decision.price:,.2f}\n"
        f"{reason}. Regime {decision.regime}, RSI {decision.rsi_value:.0f}, "
        f"confidence {decision.confidence}.{stop}"
    )


def _chunks(text: str, size: int) -> list[str]:
    """Split into pieces of at most `size`, preferring a line boundary.

    The text is HTML, so a cut in the middle of a tag would be rejected by
    Telegram. Breaking on a newline where the window has one keeps whole lines
    together, which is what a report is made of.
    """
    out: list[str] = []
    while len(text) > size:
        cut = text[:size].rfind("\n")
        if cut <= 0:
            cut = size
        out.append(text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        out.append(text)
    return out


def _requests_transport(token: str):
    def send(method: str, payload: dict, files: dict | None = None) -> bool:
        import requests

        try:
            response = requests.post(
                API.format(token=token, method=method),
                data=payload, files=files, timeout=20,
            )
            if response.status_code != 200:
                log.warning("telegram %s returned %s: %s", method,
                            response.status_code, response.text[:200])
                return False
            return True
        except Exception as exc:
            # str(exc) can embed the request URL (and thus the token) for
            # connection/timeout errors raised by requests/urllib3, so only
            # the exception type is logged, never its message.
            log.warning("telegram %s failed: %s", method, type(exc).__name__)
            return False

    return send


class Notifier:
    def __init__(self, token: str, chat_id: str, transport=None) -> None:
        self.chat_id = chat_id
        self._send = transport or _requests_transport(token)
        self._queue: list[dict] = []

    def _post(self, method: str, payload: dict, files: dict | None = None) -> bool:
        if self._send(method, payload, files):
            return True
        if files is None:  # only text is worth retrying; a temp PNG may be gone
            self._queue.append(
                {"method": method, "payload": payload, "queued_at": time.time()}
            )
        return False

    def send_text(self, text: str, silent: bool = False) -> bool:
        return self._post("sendMessage", {
            "chat_id": self.chat_id, "text": text,
            "parse_mode": "HTML", "disable_notification": silent,
        })

    def send_photo(self, path: Path, caption: str, silent: bool = False) -> bool:
        # Only the part that did not fit follows the photo. Re-sending the whole
        # caption repeated everything the user had just read, and a caption long
        # enough to overflow can be longer than a single message may be.
        overflow: list[str] = []
        if len(caption) > CAPTION_LIMIT:
            kept = caption[: CAPTION_LIMIT - 3]
            overflow = _chunks(caption[len(kept):], TEXT_LIMIT)
            caption = kept + "..."

        with open(path, "rb") as handle:
            ok = self._post(
                "sendPhoto",
                {"chat_id": self.chat_id, "caption": caption,
                 "parse_mode": "HTML", "disable_notification": silent},
                {"photo": handle},
            )
        for chunk in overflow:
            ok = self.send_text(chunk, silent=silent) and ok
        return ok

    def flush_queue(self) -> int:
        """Retry queued text sends. Returns how many went out."""
        now = time.time()
        fresh = [q for q in self._queue if now - q["queued_at"] < QUEUE_MAX_AGE_SECONDS]
        dropped = len(self._queue) - len(fresh)
        if dropped:
            log.warning("dropped %d telegram messages older than 6 hours", dropped)

        self._queue = []
        sent = 0
        for item in fresh:
            if self._send(item["method"], item["payload"], None):
                sent += 1
            else:
                self._queue.append(item)
        return sent
