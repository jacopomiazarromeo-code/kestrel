// Kestrel dashboard. No framework, no build step, no network beyond loopback.
(function () {
  "use strict";
  const POLL_MS = 15000;
  // A full replace of #lanes snaps an open data table shut and drops
  // keyboard focus and the crosshair position, on every poll tick. render()
  // skips the replace while the user looks busy with the lanes region, but
  // this bounds how long that skip can go on, so leaving focus on a chart
  // (which is how you'd use the crosshair at all) can never wedge the
  // display permanently stale.
  const MAX_STALE_MS = POLL_MS * 8;
  let timer = null;
  let lanesRenderedAt = 0;

  const fmtPrice = (v) => "$" + v.toLocaleString("en-US",
    { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const fmtTime = (ms) => new Date(ms).toLocaleString("en-US",
    { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

  // Chart geometry, shared by the renderer and the crosshair. The plot area is
  // inset by PL on the left and PR on the right (the price labels live in that
  // right gutter), so anything mapping a pointer position back to a candle has
  // to go through the same padding the candles were drawn with.
  const W = 980, H = 270, PL = 6, PR = 64, PT = 14, PB = 22;
  const IW = W - PL - PR, IH = H - PT - PB;

  // TWIN of kestrel/indicators.py:ema. The dashboard draws its EMA lines in the
  // browser and this project ships no build step and no JavaScript runtime for
  // tests, so the function exists twice, and these are the same lines the
  // strategy trades on: drift between the two copies would be a silent,
  // money-adjacent defect. Any change to either copy must be mirrored in the
  // other, keeping the seeding rule (the SMA of the first `per` values, placed
  // at index per-1), the smoothing constant 2/(per+1), and the warm-up
  // convention of one null per unfilled leading slot so index i always means
  // candle i. The one deliberate difference: too little data returns an
  // all-null series here, where Python raises, because a lane with a short
  // history must still draw.
  function ema(vals, per) {
    if (vals.length < per) return vals.map(() => null);
    const k = 2 / (per + 1), out = [];
    let e = vals.slice(0, per).reduce((a, b) => a + b, 0) / per;
    for (let i = 0; i < vals.length; i++) {
      if (i < per - 1) { out.push(null); continue; }
      if (i === per - 1) { out.push(e); continue; }
      e = vals[i] * k + e * (1 - k);
      out.push(e);
    }
    return out;
  }

  // Draws the candlestick panel as inline SVG. Filled candles are bullish and
  // hollow are bearish, so the chart reads without colour.
  function drawChart(d, opts) {
    const iw = IW, ih = IH;
    if (!d.length) return '<svg viewBox="0 0 ' + W + ' ' + H + '"></svg>';
    const lo = Math.min(...d.map((c) => c.low)), hi = Math.max(...d.map((c) => c.high));
    const pad = (hi - lo) * 0.08 || 1, LO = lo - pad, HI = hi + pad;
    const x = (i) => PL + (i + 0.5) * (iw / d.length);
    const y = (v) => PT + ih - ((v - LO) / (HI - LO)) * ih;
    const cw = Math.max(1.6, (iw / d.length) * 0.58);
    const closes = d.map((c) => c.close);
    let s = "";

    const tint = { BULL: "#26A69A", BEAR: "#EF5350" }[opts.regime];
    if (tint) s += `<rect x="${PL}" y="${PT}" width="${iw}" height="${ih}" fill="${tint}" opacity="0.055"/>`;

    for (let g = 0; g <= 3; g++) {
      const v = LO + (HI - LO) * g / 3, yy = y(v);
      s += `<line x1="${PL}" y1="${yy.toFixed(1)}" x2="${PL + iw}" y2="${yy.toFixed(1)}" stroke="#1E293B" stroke-width="1"/>`;
      s += `<text x="${PL + iw + 8}" y="${(yy + 3.5).toFixed(1)}" fill="#64748B" font-size="10">${Math.round(v).toLocaleString("en-US")}</text>`;
    }

    d.forEach((c, i) => {
      const up = c.close >= c.open, col = up ? "#26A69A" : "#EF5350", X = x(i);
      s += `<line x1="${X.toFixed(1)}" y1="${y(c.high).toFixed(1)}" x2="${X.toFixed(1)}" y2="${y(c.low).toFixed(1)}" stroke="${col}" stroke-width="1"/>`;
      const top = y(Math.max(c.open, c.close));
      const h = Math.max(1, Math.abs(y(c.open) - y(c.close)));
      s += up
        ? `<rect x="${(X - cw / 2).toFixed(1)}" y="${top.toFixed(1)}" width="${cw.toFixed(1)}" height="${h.toFixed(1)}" fill="${col}"/>`
        : `<rect x="${(X - cw / 2).toFixed(1)}" y="${top.toFixed(1)}" width="${cw.toFixed(1)}" height="${h.toFixed(1)}" fill="none" stroke="${col}" stroke-width="1.1"/>`;
    });

    const path = (arr) => {
      let out = "", started = false;
      arr.forEach((v, i) => {
        if (v == null) return;
        out += (started ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1) + " ";
        started = true;
      });
      return out;
    };
    s += `<path d="${path(ema(closes, 20))}" fill="none" stroke="#F8FAFC" stroke-width="1.5" opacity="0.75"/>`;
    s += `<path d="${path(ema(closes, 50))}" fill="none" stroke="#94A3B8" stroke-width="1.5" stroke-dasharray="4 3" opacity="0.75"/>`;

    if (opts.stop != null) {
      s += `<line x1="${PL}" y1="${y(opts.stop).toFixed(1)}" x2="${PL + iw}" y2="${y(opts.stop).toFixed(1)}" stroke="#F59E0B" stroke-width="1" stroke-dasharray="2 4" opacity="0.7"/>`;
      s += `<text x="${PL + iw + 8}" y="${(y(opts.stop) + 3.5).toFixed(1)}" fill="#F59E0B" font-size="10">stop</text>`;
    }

    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${opts.symbol}, ${opts.regime} regime, hourly candles with EMA 20 and EMA 50">${s}</svg>`;
  }

  const fmtNum = (v) => v.toLocaleString("en-US",
    { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  // Turns a symbol like "BTC/USD" into a string safe to use as an HTML id,
  // so each lane's table has an id its toggle button can point aria-controls
  // at even though exchange symbols contain slashes.
  const idFor = (symbol) => "table-" + symbol.replace(/[^a-zA-Z0-9]+/g, "-");

  // The accessible twin of the chart. A chart nobody can read with a screen
  // reader is decoration, so every panel ships this alongside the SVG. The
  // caption names the actual row count rather than a fixed "48", since a
  // symbol can have fewer candles than that (a new listing, a feed that
  // just came back up).
  function buildTable(candles) {
    const shown = candles.slice(-48).reverse();
    const rows = shown.map((c) =>
      `<tr><td>${fmtTime(c.ts)}</td><td class="n">${fmtNum(c.open)}</td>` +
      `<td class="n">${fmtNum(c.high)}</td><td class="n">${fmtNum(c.low)}</td>` +
      `<td class="n">${fmtNum(c.close)}</td></tr>`).join("");
    const n = shown.length;
    return `<table class="ohlc"><caption>Last ${n} hourly ${n === 1 ? "candle" : "candles"}</caption>
      <thead><tr><th>Time</th><th>Open</th><th>High</th><th>Low</th><th>Close</th></tr></thead>
      <tbody>${rows}</tbody></table>`;
  }

  // Crosshair readout. Pointer moves it; arrow keys move it too, because a
  // tooltip that only answers to a mouse is not reachable for everyone.
  // Called for every lane, including one with no candles and therefore no
  // .readout-tip (see lane()), so the guard below is the primary defence and
  // not a formality. It checks both the element and the data, so deleting
  // either half of it still leaves the other standing.
  function attachCrosshair(box, candles) {
    const svg = box.querySelector("svg");
    const readout = box.querySelector(".readout-tip");
    if (!svg || !readout || !candles.length) return;
    let index = candles.length - 1;

    function show(i) {
      index = Math.max(0, Math.min(candles.length - 1, i));
      const c = candles[index];
      readout.textContent =
        `${fmtTime(c.ts)}  O ${fmtNum(c.open)}  H ${fmtNum(c.high)}  ` +
        `L ${fmtNum(c.low)}  C ${fmtNum(c.close)}`;
    }

    svg.addEventListener("pointermove", (event) => {
      const rect = svg.getBoundingClientRect();
      const ratio = (event.clientX - rect.left) / rect.width;
      // The SVG scales to the lane width, so map back into viewBox units, out
      // of the left padding, then divide by the per-candle stride. drawChart
      // centres candle i at PL + (i + 0.5) * stride, and the -0.5 inverts that
      // centring. Ignoring the padding put the readout about 3% out mid-chart
      // and made the rightmost 7% of the lane all report the last candle.
      const stride = IW / candles.length;
      show(Math.round((ratio * W - PL) / stride - 0.5));
    });
    svg.addEventListener("pointerleave", () => show(candles.length - 1));
    svg.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") { show(index - 1); event.preventDefault(); }
      if (event.key === "ArrowRight") { show(index + 1); event.preventDefault(); }
    });
    svg.setAttribute("tabindex", "0");
    show(index);
  }

  function lane(symbol, info, candles) {
    const action = (info.last_action || "STAY_OUT").replace("_", " ");
    const inPos = info.position.state === "LONG" ? 1 : 0;
    const glyph = inPos ? "▲" : "○";
    const extra = info.extra || {};
    const conf = extra.confidence || 0;
    const ticks = Array.from({ length: 10 }, (_, i) =>
      `<span class="tick${i < Math.round(conf / 10) ? " on" : ""}"></span>`).join("");
    const price = extra.price != null ? fmtPrice(extra.price) : "no data";
    const chg = extra.change_pct != null ? extra.change_pct : 0;
    const stopLine = info.position.stop_price != null
      ? `<span>stop <b>${fmtPrice(info.position.stop_price)}</b></span>`
      : "<span>no position</span>";

    // A lane with no candles has nothing for the crosshair to read out and
    // nothing honest to put in a table, so it gets neither: the readout
    // tip, the toggle button, and the table only exist when there is real
    // data behind them. The chart area still renders (drawChart already
    // draws an empty <svg> for zero candles), just without affordances
    // that would claim to have data they don't.
    const tableId = idFor(symbol);
    const affordances = candles.length
      ? `<div class="readout-tip" aria-live="polite"></div>
        <button class="tabletoggle" aria-expanded="false" aria-controls="${tableId}"
                data-symbol="${symbol}">Show data table</button>
        <div class="tablewrap" id="${tableId}" hidden>${buildTable(candles)}</div>`
      : "";

    return `<div class="lane">
      <div class="readout">
        <div class="sym">${symbol}</div>
        <div class="action" data-in="${inPos}"><span class="glyph" aria-hidden="true">${glyph}</span>${action}</div>
        <div class="price">${price}</div>
        <div class="chg" data-up="${chg >= 0 ? 1 : 0}">${chg >= 0 ? "+" : ""}${chg.toFixed(2)}% 24h</div>
        <div class="meta"><span>regime <b>${extra.regime || "unknown"}</b></span>${stopLine}</div>
        <div class="conf"><span class="ticks">${ticks}</span><span class="n">${conf}</span></div>
      </div>
      <div class="chart">
        ${drawChart(candles, { symbol: symbol, regime: extra.regime,
                               stop: info.position.stop_price })}
        ${affordances}
      </div>
    </div>`;
  }

  async function getJSON(path) {
    const response = await fetch(path, { cache: "no-store" });
    if (!response.ok) throw new Error(path + " returned " + response.status);
    return response.json();
  }

  // True while the user is visibly using the lanes region: a data table is
  // open, or keyboard focus is somewhere inside it (a chart or a toggle).
  function isLanesBusy(lanes) {
    if (lanes.querySelector(".tablewrap:not([hidden])")) return true;
    return lanes.contains(document.activeElement);
  }

  async function render() {
    const lanes = document.getElementById("lanes");
    let state;
    try {
      state = await getJSON("/api/state");
    } catch (err) {
      lanes.innerHTML = '<p class="banner">Kestrel is not running. Start it by ' +
        'double-clicking Kestrel.command, or run: .venv/bin/python -m kestrel run</p>';
      document.getElementById("status").textContent = "not running";
      return;
    }

    const symbols = Object.keys(state.symbols);
    const anyOpen = symbols.some((s) => state.symbols[s].position.state === "LONG");
    document.getElementById("stateline").dataset.live = anyOpen ? "1" : "0";
    document.getElementById("status").textContent =
      (state.meta.stale ? "stale, last check " : "watching, last check ") +
      (state.meta.last_check || "unknown");
    document.body.classList.toggle("stale", Boolean(state.meta.stale));

    if (!symbols.length) {
      lanes.innerHTML = '<p class="empty">No signals yet. Kestrel is warming up.</p>';
      return;
    }

    const staleBanner = state.meta.stale
      ? '<p class="banner">No fresh market data for over 2 hours. These numbers are old.</p>'
      : "";
    const laneCandles = [];
    const blocks = await Promise.all(symbols.map(async (symbol, i) => {
      let candles = [];
      try {
        candles = (await getJSON("/api/candles?symbol=" + encodeURIComponent(symbol))).candles;
      } catch (err) { /* a lane with no candles still shows its readout */ }
      laneCandles[i] = candles;
      return lane(symbol, state.symbols[symbol], candles);
    }));

    // Skip the replace while the user looks busy with the lanes region
    // (see isLanesBusy and the MAX_STALE_MS comment above): the status
    // line, stateline and ledger below still update every tick, just not
    // this region, so a skipped tick shows one poll interval's old candles
    // rather than snapping a table shut or dropping focus mid arrow-key
    // navigation.
    const busy = isLanesBusy(lanes) && Date.now() - lanesRenderedAt < MAX_STALE_MS;
    if (!busy) {
      lanes.innerHTML = staleBanner + blocks.join("");
      lanesRenderedAt = Date.now();

      document.querySelectorAll(".lane").forEach((laneEl, i) => {
        attachCrosshair(laneEl.querySelector(".chart"), laneCandles[i] || []);
      });
      document.querySelectorAll(".tabletoggle").forEach((button) => {
        button.addEventListener("click", () => {
          const wrap = button.nextElementSibling;
          const open = !wrap.hidden;
          wrap.hidden = open;
          button.setAttribute("aria-expanded", String(!open));
          button.textContent = open ? "Show data table" : "Hide data table";
        });
      });
    }

    try {
      const ledger = await getJSON("/api/ledger");
      const s = ledger.summary;
      const pnl = document.getElementById("pnl");
      pnl.textContent = (s.total_pct >= 0 ? "+" : "") + s.total_pct.toFixed(1) + "%";
      pnl.dataset.up = s.total_pct >= 0 ? "1" : "0";
      document.getElementById("lstats").textContent = s.trades === 0
        ? "no closed trades yet"
        : `${s.trades} trades, ${s.wins} green ${s.losses} red`;
      document.getElementById("history").innerHTML = ledger.entries.slice().reverse()
        .map((e) => `<tr><td>${fmtTime(e.ts)}</td><td>${e.symbol}</td>` +
          `<td class="n">${e.action.replace("_", " ")}</td>` +
          `<td class="n">${fmtPrice(e.price)}</td><td>${e.confidence}</td></tr>`).join("");
    } catch (err) { /* the ledger is optional; the lanes are the point */ }
  }

  function start() { stop(); render(); timer = setInterval(render, POLL_MS); }
  function stop() { if (timer) { clearInterval(timer); timer = null; } }

  document.addEventListener("visibilitychange",
    () => (document.hidden ? stop() : start()));
  start();

  window.KESTREL = { render: render, drawChart: drawChart, buildTable: buildTable };
})();
