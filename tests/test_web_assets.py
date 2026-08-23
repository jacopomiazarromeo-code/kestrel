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

def test_palette_tokens_are_exact():
    css = (WEB / "kestrel.css").read_text()
    for token, value in [
        ("--bg", "#0F172A"), ("--fg", "#F8FAFC"), ("--muted", "#94A3B8"),
        ("--accent", "#F59E0B"), ("--bull", "#26A69A"), ("--bear", "#EF5350"),
    ]:
        assert f"{token}:{value}" in css.replace(" ", ""), f"{token} wrong or missing"

def test_only_one_accent_colour_is_used():
    css = (WEB / "kestrel.css").read_text()
    hexes = set(h.upper() for h in re.findall(r"#[0-9a-fA-F]{6}", css))
    allowed = {"#0F172A", "#F8FAFC", "#94A3B8", "#64748B", "#F59E0B",
               "#26A69A", "#EF5350", "#334155", "#1E293B", "#172033"}
    assert hexes <= allowed, f"unexpected colours: {hexes - allowed}"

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
