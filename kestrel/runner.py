"""The tick loop. The only module that knows about all the others."""
from __future__ import annotations
import logging
import time
from datetime import datetime

from kestrel.chart import Panel, render_report
from kestrel.config import Config
from kestrel.ledger import append_entry, read_entries, summarise
from kestrel.market import MarketError, MarketFeed
from kestrel.notifier import Notifier, ReportRow, format_change, format_report
from kestrel.scheduler import due_slot, is_silent, local_now
from kestrel.server import DashboardData
from kestrel.signals import Candle, Decision, Position, decide, stop_breached
from kestrel.state import load_state, save_state

log = logging.getLogger(__name__)

CANDLES_1H = 500
CANDLES_4H = 300


class Runner:
    def __init__(self, cfg: Config, feed: MarketFeed, notifier: Notifier,
                 data: DashboardData, now_fn=None) -> None:
        self.cfg = cfg
        self.feed = feed
        self.notifier = notifier
        self.data = data
        self._now = now_fn or (lambda: local_now(cfg.schedule))
        self.state = load_state(data.state_path)

    # ---------- helpers ----------

    def _position(self, symbol: str) -> Position:
        return self.state.positions.get(symbol, Position.flat())

    def _record(self, symbol: str, action: str, price: float,
                confidence: int, regime: str, now: datetime) -> None:
        append_entry(self.data.ledger_path, {
            "ts": int(now.timestamp() * 1000), "symbol": symbol, "action": action,
            "price": price, "confidence": confidence, "regime": regime,
        })

    def _cooldown_passed(self, symbol: str, now: datetime) -> bool:
        last = self.state.last_action_ts.get(symbol)
        if last is None:
            return True
        elapsed = now.timestamp() - last
        return elapsed >= self.cfg.alerts.change_cooldown_minutes * 60

    # ---------- lifecycle ----------

    def startup(self) -> None:
        lines = ["Kestrel is up and watching " + ", ".join(self.cfg.market.symbols) + "."]
        for symbol in self.cfg.market.symbols:
            action = self.state.last_action.get(symbol, "STAY_OUT").replace("_", " ")
            lines.append(f"{symbol}: {action}")
        self.notifier.send_text("\n".join(lines), silent=True)

    def tick(self) -> None:
        now = self._now()
        self.notifier.flush_queue()
        rows: list[ReportRow] = []
        panels: list[Panel] = []
        any_fetch_ok = False

        for symbol in self.cfg.market.symbols:
            # One symbol's failure must not cost the other symbol its tick, so
            # everything from the fetch to the dashboard update sits inside this
            # try. MarketError is the routine, expected failure and its message
            # names the exchange that refused; anything else is a bug, and is
            # logged by TYPE only, because an exception message from a network
            # library can embed a URL and a URL can embed a credential.
            try:
                one_h = self.feed.fetch(symbol, self.cfg.strategy.entry_timeframe, CANDLES_1H)
                four_h = self.feed.fetch(symbol, self.cfg.strategy.regime_timeframe, CANDLES_4H)
                live = self.feed.last_price(symbol)
                any_fetch_ok = True

                prior = self._position(symbol)

                # A stop is checked against the live price on every tick, not only on
                # a candle close. Slow to enter, fast to protect.
                decision = decide(one_h, four_h, prior, self.cfg.strategy)

                stop_broke = stop_breached(live, prior)
                if stop_broke:
                    # The live path overrides whatever the closed candle said. It books
                    # the exit at the live price, and the resulting FLAT position means
                    # the candle-close path cannot fire again for this position.
                    decision = Decision(
                        action="SELL",
                        position=Position.flat(),
                        regime=decision.regime,
                        confidence=decision.confidence,
                        price=live,
                        rsi_value=decision.rsi_value,
                        atr_value=decision.atr_value,
                        reasons=[
                            f"live price {live:,.2f} broke the stop {prior.stop_price:,.2f}"
                        ],
                    )

                self.state.positions[symbol] = decision.position

                # A change alert means the POSITION flipped, not merely that the word
                # changed. BUY then HOLD is the same position two ticks running, and
                # alerting on it would page the user for standing still.
                previous = self.state.last_action.get(symbol)
                flipped = decision.action in ("BUY", "SELL")
                if flipped:
                    # The ledger records what the bot DID, and is never gated on
                    # whether the user was told about it. Gating it on the alert
                    # cooldown dropped entire trades out of the P&L: a suppressed
                    # BUY left the later SELL unmatched, and an unmatched SELL is
                    # reported by summarise() as no trade at all.
                    self._record(symbol, decision.action, decision.price,
                                 decision.confidence, decision.regime, now)
                    # A live stop breach is a risk control, not a routine signal: it
                    # must never be swallowed by the change-alert cooldown, or a
                    # cooldown that exists to stop alert spam would instead be hiding
                    # an emergency exit.
                    if stop_broke or self._cooldown_passed(symbol, now):
                        self.notifier.send_text(
                            format_change(symbol, previous or "STAY_OUT", decision))
                    # The cooldown counts from the last real position change. Stamping
                    # it on a tick where nothing flipped would start the silence from
                    # an event that never happened, and on a fresh state file that
                    # silence would swallow the first genuine signal.
                    self.state.last_action_ts[symbol] = int(now.timestamp())
                self.state.last_action[symbol] = decision.action

                change_pct = _change_pct(one_h)
                rows.append(ReportRow(
                    symbol=symbol, action=decision.action, price=decision.price,
                    change_pct=change_pct, regime=decision.regime,
                    confidence=decision.confidence,
                    stop=decision.position.stop_price,
                ))
                panels.append(Panel(
                    symbol=symbol, candles=one_h, regime=decision.regime,
                    action=decision.action.replace("_", " "), price=decision.price,
                    change_pct=change_pct, stop=decision.position.stop_price,
                    markers=_markers_for(symbol, one_h, read_entries(self.data.ledger_path)),
                ))
                self.data.update(symbol, one_h[-168:])
                self.data.meta.setdefault("symbols", {})[symbol] = {
                    "price": decision.price, "change_pct": change_pct,
                    "regime": decision.regime, "confidence": decision.confidence,
                }
            except MarketError as exc:
                log.warning("market fetch failed for %s: %s", symbol, exc)
            except Exception as exc:
                log.warning("tick failed for %s: %s", symbol, type(exc).__name__)

        if any_fetch_ok:
            self.state.last_fetch_ok_ts = int(now.timestamp())
            self.state.last_blind_alert_ts = None

        self.data.meta["last_check"] = now.strftime("%H:%M:%S %Z")
        self.data.meta["stale"] = self._is_blind(now)

        self._maybe_report(now, rows, panels)
        self._maybe_blind_alert(now)
        save_state(self.data.state_path, self.state)

    # ---------- reporting ----------

    def _maybe_report(self, now: datetime, rows: list[ReportRow],
                      panels: list[Panel]) -> None:
        if not rows:
            return
        due = due_slot(now, self.cfg.schedule, self.state.last_report_slot)
        if due is None:
            return
        slot, late = due
        note = (f"scheduled {slot[-2:]}:00, sent {now.strftime('%H:%M')}") if late else None
        summary = summarise(read_entries(self.data.ledger_path))
        caption = format_report(rows, summary, note)

        out = self.cfg.root / "logs" / "report.png"
        render_report(panels, out, self.cfg.strategy.entry_fast,
                      self.cfg.strategy.entry_slow)
        self.notifier.send_photo(out, caption, silent=is_silent(slot, self.cfg.schedule))
        self.state.last_report_slot = slot

    # ---------- health ----------

    def _is_blind(self, now: datetime) -> bool:
        last = self.state.last_fetch_ok_ts
        if last is None:
            return False
        gap = now.timestamp() - last
        return gap > self.cfg.alerts.blind_alert_after_hours * 3600

    def _maybe_blind_alert(self, now: datetime) -> None:
        if not self._is_blind(now):
            return
        last_alert = self.state.last_blind_alert_ts
        if last_alert is not None and now.timestamp() - last_alert < 6 * 3600:
            return
        hours = (now.timestamp() - self.state.last_fetch_ok_ts) / 3600
        self.notifier.send_text(
            f"Kestrel is blind. No market data for {hours:.1f} hours. "
            f"Signals below are stale until this clears."
        )
        self.state.last_blind_alert_ts = int(now.timestamp())

    # ---------- loop ----------

    def run_forever(self) -> None:
        self.startup()
        interval = self.cfg.schedule.tick_minutes * 60
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("tick failed, continuing")
            time.sleep(interval)


def _markers_for(symbol: str, candles: list[Candle],
                 entries: list[dict]) -> list[tuple[int, str]]:
    """Map past BUY/SELL entries onto candle indices so the chart can mark them.

    An entry is attached to the last candle that opened at or before it, which is
    the candle the decision was actually made on.
    """
    marks: list[tuple[int, str]] = []
    for entry in entries:
        if entry.get("symbol") != symbol or entry.get("action") not in ("BUY", "SELL"):
            continue
        ts = entry.get("ts", 0)
        index = None
        for i, candle in enumerate(candles):
            if candle.ts <= ts:
                index = i
            else:
                break
        if index is not None:
            marks.append((index, entry["action"]))
    return marks


def _change_pct(candles: list[Candle]) -> float:
    if len(candles) < 25:
        return 0.0
    old, new = candles[-25].close, candles[-1].close
    return ((new - old) / old * 100.0) if old else 0.0
