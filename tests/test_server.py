import json
import urllib.request
import urllib.error
import pytest
from pathlib import Path
from kestrel.server import DashboardData, serve, BIND_HOST
from kestrel.signals import Candle, Position
from kestrel.state import BotState, save_state

def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return r.status, r.read().decode()

@pytest.fixture
def running(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>Kestrel</h1>")
    (web / "kestrel.css").write_text("body{}")
    (web / "kestrel.js").write_text("// js")
    save_state(tmp_path / "state.json",
               BotState({"BTC/USD": Position("LONG", 100.0, 95.0)},
                        {"BTC/USD": "BUY"}, {"BTC/USD": 1}, "2026-08-22T14", 999, None))
    (tmp_path / "ledger.jsonl").write_text(
        json.dumps({"ts": 1, "symbol": "BTC/USD", "action": "BUY",
                    "price": 100.0, "confidence": 80, "regime": "BULL"}) + "\n")
    data = DashboardData(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        candles={"BTC/USD": [Candle(0, 1, 2, 0.5, 1.5, 3.0)]},
        meta={"last_check": "14:02:15 ET", "stale": False},
    )
    server = serve(data, port=0, web_dir=web)
    yield server.server_address[1]
    server.shutdown()

def test_binds_loopback_only():
    assert BIND_HOST == "127.0.0.1"

def test_serves_the_index(running):
    status, body = get(running, "/")
    assert status == 200 and "Kestrel" in body

def test_serves_css_and_js(running):
    assert get(running, "/kestrel.css")[0] == 200
    assert get(running, "/kestrel.js")[0] == 200

def test_state_api_shape(running):
    payload = json.loads(get(running, "/api/state")[1])
    assert payload["symbols"]["BTC/USD"]["position"]["state"] == "LONG"
    assert payload["meta"]["stale"] is False

def test_candles_api(running):
    payload = json.loads(get(running, "/api/candles?symbol=BTC/USD")[1])
    assert payload["candles"][0]["close"] == 1.5

def test_candles_api_unknown_symbol_is_404(running):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(running, "/api/candles?symbol=DOGE/USD")
    assert exc.value.code == 404

def test_ledger_api(running):
    payload = json.loads(get(running, "/api/ledger")[1])
    assert payload["summary"]["trades"] == 0
    assert len(payload["entries"]) == 1

def test_unknown_path_is_404(running):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(running, "/secrets")
    assert exc.value.code == 404

def test_path_traversal_is_refused(running):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(running, "/../../../etc/passwd")
    assert exc.value.code == 404

def test_post_is_refused(running):
    request = urllib.request.Request(f"http://127.0.0.1:{running}/api/state",
                                     data=b"{}", method="POST")
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(request, timeout=5)
    assert exc.value.code in (404, 501)

def test_symlink_escaping_web_dir_is_refused(tmp_path):
    # /../../../etc/passwd never reaches the resolve()-based containment
    # check: it fails the earlier whitelist lookup and 404s for that reason
    # alone, which does not prove the containment check itself works. This
    # test targets that check directly: a whitelisted filename that is a
    # symlink pointing outside web_dir must still be refused.
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>Kestrel</h1>")
    (web / "kestrel.css").write_text("body{}")
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET")
    (web / "kestrel.js").symlink_to(secret)

    save_state(tmp_path / "state.json", BotState({}, {}, {}, None, None, None))
    (tmp_path / "ledger.jsonl").write_text("")
    data = DashboardData(state_path=tmp_path / "state.json",
                          ledger_path=tmp_path / "ledger.jsonl")
    server = serve(data, port=0, web_dir=web)
    try:
        port = server.server_address[1]
        with pytest.raises(urllib.error.HTTPError) as exc:
            get(port, "/kestrel.js")
        assert exc.value.code == 404
    finally:
        server.shutdown()

def request(port, path, host):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                 headers={"Host": host})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.status, r.read().decode()

def test_a_request_arriving_under_another_hostname_is_refused(running):
    """DNS rebinding: any website can resolve its own name to 127.0.0.1 and
    then read this API from the browser, because the socket cannot tell that
    request from a local one. The Host header still names that site."""
    for path in ("/api/state", "/api/ledger", "/"):
        with pytest.raises(urllib.error.HTTPError) as exc:
            request(running, path, host="rebind.example.com")
        assert exc.value.code == 403, path

def test_both_loopback_hostnames_are_accepted(running):
    for host in (f"localhost:{running}", f"127.0.0.1:{running}", "localhost"):
        assert request(running, "/api/state", host=host)[0] == 200, host
