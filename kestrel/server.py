"""The dashboard's HTTP surface.

Bound to loopback and read-only, on purpose and permanently. The page shows
positions and history and has no login precisely because it cannot be reached
from off this machine. BIND_HOST is a constant rather than a config value so
that exposing it takes a deliberate code change and a code review.
"""
from __future__ import annotations
import json
import logging
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from kestrel.ledger import read_entries, summarise
from kestrel.signals import Candle
from kestrel.state import load_state

log = logging.getLogger(__name__)

BIND_HOST = "127.0.0.1"
# The only Host header values a genuine local browser can send to a loopback
# socket. Anything else means the request arrived through a name that resolves
# here, which is what a DNS rebinding attack looks like.
ALLOWED_HOSTS = ("127.0.0.1", "localhost")

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/kestrel.css": ("kestrel.css", "text/css; charset=utf-8"),
    "/kestrel.js": ("kestrel.js", "text/javascript; charset=utf-8"),
}


@dataclass
class DashboardData:
    state_path: Path
    ledger_path: Path
    candles: dict[str, list[Candle]] = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def update(self, symbol: str, candles: list[Candle]) -> None:
        with self._lock:
            self.candles[symbol] = candles

    def get_candles(self, symbol: str) -> list[Candle] | None:
        # Same lock as update(): candles is written by the tick loop and
        # read by request threads, so both sides go through it.
        with self._lock:
            return self.candles.get(symbol)

    def snapshot(self) -> dict:
        state = load_state(self.state_path)
        with self._lock:
            meta = dict(self.meta)
        return {
            "symbols": {
                symbol: {
                    "position": {
                        "state": position.state,
                        "entry_price": position.entry_price,
                        "stop_price": position.stop_price,
                    },
                    "last_action": state.last_action.get(symbol),
                    "extra": meta.get("symbols", {}).get(symbol, {}),
                }
                for symbol, position in state.positions.items()
            },
            "meta": meta,
        }


def _handler_class(data: DashboardData, web_dir: Path):
    # Resolved once, here, rather than on every request: web_dir may be a
    # relative path, and re-resolving per request would tie the security
    # check to whatever the process's current working directory happens to
    # be at that moment instead of to what the caller of serve() meant.
    resolved_web_dir = web_dir.resolve()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # keep the bot log readable
            log.debug("http %s", fmt % args)

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, payload: dict, status: int = 200) -> None:
            self._send(status, json.dumps(payload).encode(),
                       "application/json; charset=utf-8")

        def _not_found(self) -> None:
            self._send(404, b'{"error":"not found"}',
                       "application/json; charset=utf-8")

        def do_GET(self):  # noqa: N802
            try:
                self._route()
            except Exception:
                # A handler bug must not take the daemon thread down silently,
                # and must not hang the client either. Log it loudly (this
                # runs inside the bot process) and answer with a clean 500
                # instead of letting the exception propagate into the
                # framework's default stderr traceback.
                log.exception("unhandled error serving %s", self.path)
                try:
                    self._send(500, b'{"error":"internal error"}',
                               "application/json; charset=utf-8")
                except Exception:
                    pass  # the connection is already broken; nothing to do

        def _host_is_loopback(self) -> bool:
            host = self.headers.get("Host", "")
            name = host.rsplit(":", 1)[0] if ":" in host else host
            return name in ALLOWED_HOSTS

        def _route(self) -> None:
            if not self._host_is_loopback():
                # DNS rebinding: a page on any website can point its own
                # hostname at 127.0.0.1 and then read this API from the
                # browser, because the socket cannot tell that request from a
                # local one. The Host header still carries the attacker's name,
                # so refusing every name but loopback closes it. Nothing served
                # here is secret, but a read-only view of someone's positions
                # is still nobody else's business.
                return self._send(403, b'{"error":"forbidden"}',
                                  "application/json; charset=utf-8")

            parsed = urlparse(self.path)
            route = parsed.path

            if route in STATIC:
                name, content_type = STATIC[route]
                candidate = (web_dir / name).resolve()
                # Belt and suspenders: name always comes from the fixed
                # STATIC map above, never from the request, so this can only
                # trip if a whitelisted filename turns out to be (or sit
                # behind) a symlink that escapes web_dir.
                if resolved_web_dir not in candidate.parents or not candidate.exists():
                    return self._not_found()
                return self._send(200, candidate.read_bytes(), content_type)

            if route == "/api/state":
                return self._json(data.snapshot())

            if route == "/api/candles":
                symbol = parse_qs(parsed.query).get("symbol", [""])[0]
                candles = data.get_candles(symbol)
                if candles is None:
                    return self._not_found()
                return self._json({
                    "symbol": symbol,
                    "candles": [
                        {"ts": c.ts, "open": c.open, "high": c.high,
                         "low": c.low, "close": c.close, "volume": c.volume}
                        for c in candles
                    ],
                })

            if route == "/api/ledger":
                entries = read_entries(data.ledger_path)
                summary = summarise(entries)
                return self._json({
                    "entries": entries[-50:],
                    "summary": {
                        "total_pct": summary.total_pct, "trades": summary.trades,
                        "wins": summary.wins, "losses": summary.losses,
                        "open_symbols": summary.open_symbols,
                    },
                })

            return self._not_found()

    return Handler


def serve(data: DashboardData, port: int, web_dir: Path) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((BIND_HOST, port), _handler_class(data, web_dir))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    log.info("dashboard on http://%s:%d", BIND_HOST, server.server_address[1])
    return server
