"""The PNG that rides along with the Telegram report.

Same palette as the dashboard, same encodings: filled candles are bullish,
hollow are bearish, EMA fast is solid and EMA slow is dashed, so the chart
survives colourblindness and a greyscale screenshot.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display in a background process; must precede pyplot
import matplotlib.pyplot as plt  # noqa: E402

from kestrel.indicators import ema  # noqa: E402
from kestrel.signals import Candle  # noqa: E402

BG = "#0F172A"
FG = "#F8FAFC"
MUTED = "#94A3B8"
DIM = "#64748B"
ACCENT = "#F59E0B"
BULL = "#26A69A"
BEAR = "#EF5350"
SOFT = "#1E293B"

WINDOW = 168  # 7 days of hourly candles


@dataclass(frozen=True)
class Panel:
    symbol: str
    candles: list[Candle]
    regime: str
    action: str
    price: float
    change_pct: float
    stop: float | None
    markers: list[tuple[int, str]]


def _safe_ema(closes: list[float], period: int) -> list[float | None]:
    if len(closes) < period:
        return [None] * len(closes)
    return ema(closes, period)


def _draw(ax, panel: Panel, fast: int, slow: int) -> None:
    window = panel.candles[-WINDOW:]
    offset = len(panel.candles) - len(window)
    closes = [c.close for c in window]

    ax.set_facecolor(BG)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=DIM, labelsize=8, length=0)
    ax.grid(True, color=SOFT, linewidth=0.7)
    ax.set_axisbelow(True)

    tint = {"BULL": BULL, "BEAR": BEAR}.get(panel.regime)
    if tint:
        ax.axhspan(min(c.low for c in window), max(c.high for c in window),
                   color=tint, alpha=0.055, zorder=0)

    for i, candle in enumerate(window):
        rising = candle.close >= candle.open
        colour = BULL if rising else BEAR
        ax.plot([i, i], [candle.low, candle.high], color=colour, linewidth=0.8, zorder=2)
        bottom = min(candle.open, candle.close)
        height = max(abs(candle.close - candle.open), 1e-9)
        ax.bar(i, height, bottom=bottom, width=0.62, zorder=3,
               color=colour if rising else "none",
               edgecolor=colour, linewidth=0.9)

    for period, colour, style in ((fast, FG, "-"), (slow, MUTED, "--")):
        values = _safe_ema(closes, period)
        xs = [i for i, v in enumerate(values) if v is not None]
        ys = [v for v in values if v is not None]
        if xs:
            ax.plot(xs, ys, color=colour, linestyle=style, linewidth=1.4,
                    alpha=0.8, zorder=4)

    if panel.stop is not None:
        ax.axhline(panel.stop, color=ACCENT, linestyle=":", linewidth=1.1,
                   alpha=0.85, zorder=5)

    for index, kind in panel.markers:
        i = index - offset
        if 0 <= i < len(window):
            ax.annotate("BUY" if kind == "BUY" else "SELL",
                        xy=(i, window[i].low), xytext=(0, -12),
                        textcoords="offset points", ha="center",
                        color=ACCENT, fontsize=7)

    ax.set_xlim(-1, len(window))
    ax.set_title(
        f"{panel.symbol}   ${panel.price:,.2f}   {panel.change_pct:+.2f}% 24h   "
        f"{panel.action}   regime {panel.regime}",
        color=FG, fontsize=10, loc="left", pad=8,
    )


def render_report(panels: list[Panel], out_path: Path, fast: int, slow: int) -> Path:
    if not panels:
        raise ValueError("render_report needs at least one panel")

    figure, axes = plt.subplots(
        len(panels), 1, figsize=(10, 3.1 * len(panels)), dpi=120,
        facecolor=BG, squeeze=False,
    )
    try:
        for ax, panel in zip(axes[:, 0], panels):
            _draw(ax, panel, fast, slow)

        figure.tight_layout(pad=1.6)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(out_path, facecolor=BG, bbox_inches="tight")
    finally:
        plt.close(figure)
    return out_path
