import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"

def test_the_three_assets_exist():
    for name in ("index.html", "kestrel.css", "kestrel.js"):
        assert (WEB / name).exists(), f"{name} is missing"

def test_no_external_requests_anywhere():
    """No CDN, no webfont, no remote anything. The page must work offline."""
    for name in ("index.html", "kestrel.css", "kestrel.js"):
        text = (WEB / name).read_text()
        assert "http://" not in text.replace("http://127.0.0.1", "")
        assert "https://" not in text
        assert "@import" not in text

def test_no_em_dash_in_any_visible_asset():
    for name in ("index.html", "kestrel.css", "kestrel.js"):
        text = (WEB / name).read_text()
        assert "—" not in text and "–" not in text, f"em-dash in {name}"

# The palette, enumerated in one place. --accent is the only accent: a second
# warm colour would have to be added here to pass, which is the point.
PALETTE = {
    "--bg": "#0F172A", "--fg": "#F8FAFC", "--muted": "#94A3B8",
    "--dim": "#64748B", "--accent": "#F59E0B", "--bull": "#26A69A",
    "--bear": "#EF5350", "--line": "#334155", "--line-soft": "#1E293B",
    "--line-hair": "#172033",
}

def _declared_tokens(css: str) -> dict:
    return {name: value.upper() for name, value
            in re.findall(r"(--[a-z0-9-]+):(#[0-9a-fA-F]{6})", css.replace(" ", ""))}

def test_the_palette_is_exactly_the_enumerated_tokens():
    assert _declared_tokens((WEB / "kestrel.css").read_text()) == PALETTE

def test_no_colour_is_used_outside_the_palette_tokens():
    """Every hex in the stylesheet must be a token declaration, so the palette
    stays enumerable in one place instead of drifting into loose literals."""
    css = (WEB / "kestrel.css").read_text().replace(" ", "")
    literals = re.findall(r"#[0-9a-fA-F]{6}", css)
    assert len(literals) == len(_declared_tokens(css)), (
        "a colour literal is used outside the :root token list")

def test_the_chart_paints_only_palette_colours():
    """The SVG is written in JavaScript, where CSS variables are not in reach,
    so its literals are checked against the same enumerated palette."""
    js = (WEB / "kestrel.js").read_text()
    used = {h.upper() for h in re.findall(r"#[0-9a-fA-F]{6}", js)}
    assert used <= set(PALETTE.values()), f"off-palette colours: {used - set(PALETTE.values())}"

def test_the_paper_pnl_colour_follows_its_sign():
    """The measured result is negative, so painting .pnl bullish unconditionally
    means the colour contradicts the number the user is reading."""
    css = (WEB / "kestrel.css").read_text().replace(" ", "")
    js = (WEB / "kestrel.js").read_text()
    assert '.pnl[data-up="1"]{color:var(--bull)}' in css
    assert '.pnl[data-up="0"]{color:var(--bear)}' in css
    base = re.search(r"\.pnl\{([^}]*)\}", css).group(1)
    assert "color:" not in base, "the .pnl base rule still paints a fixed colour"
    assert "pnl.dataset.up" in js, "nothing sets the attribute the CSS keys on"

def test_reduced_motion_is_respected():
    assert "prefers-reduced-motion" in (WEB / "kestrel.css").read_text()

def test_javascript_exposes_its_entry_points():
    js = (WEB / "kestrel.js").read_text()
    assert "window.KESTREL" in js
    assert "drawChart" in js and "render" in js

def test_no_fake_data_generator_survived_the_port():
    js = (WEB / "kestrel.js").read_text()
    assert "function series(" not in js, "the mockup's fake-data generator was left in"

def test_polling_pauses_when_the_tab_is_hidden():
    assert "visibilitychange" in (WEB / "kestrel.js").read_text()

def test_charts_have_a_table_fallback():
    js = (WEB / "kestrel.js").read_text()
    assert "buildTable" in js
    assert "<table" in js

def test_table_toggle_is_a_real_button_with_a_label():
    js = (WEB / "kestrel.js").read_text()
    assert "<button" in js
    assert "aria-expanded" in js

def test_crosshair_is_keyboard_reachable_not_hover_only():
    js = (WEB / "kestrel.js").read_text()
    assert "keydown" in js
    assert "ArrowLeft" in js and "ArrowRight" in js

def test_focus_is_visible():
    assert ":focus-visible" in (WEB / "kestrel.css").read_text()
