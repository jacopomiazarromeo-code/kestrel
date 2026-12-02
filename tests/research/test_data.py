import hashlib

import numpy as np

from kestrel.research.data import aggregate_4h, sha256_file

H = 3600 * 1000


def hourly(start_h, n, price=lambda i: 100.0 + i):
    return [[(start_h + i) * H, price(i), price(i) + 2, price(i) - 2, price(i) + 1, 10.0] for i in range(n)]


def test_four_hourly_bars_become_one_with_open_first_close_last():
    rows = hourly(0, 4)  # 00:00-03:00 UTC on 1970-01-01
    ts, o, h, l, c, v = aggregate_4h(rows)
    assert list(ts) == [0]
    assert (o[0], c[0]) == (100.0, 104.0)
    assert h[0] == 105.0 and l[0] == 98.0 and v[0] == 40.0


def test_bars_align_to_utc_multiples_of_four_hours():
    ts, *_ = aggregate_4h(hourly(0, 12))
    assert list(ts) == [0, 4 * H, 8 * H]


def test_an_incomplete_trailing_bar_is_dropped():
    ts, *_ = aggregate_4h(hourly(0, 6))
    assert list(ts) == [0]


def test_a_missing_hour_carries_the_previous_close_with_zero_volume():
    rows = hourly(0, 4)
    del rows[2]
    ts, o, h, l, c, v = aggregate_4h(rows)
    assert list(ts) == [0] and v[0] == 30.0 and c[0] == 104.0


def test_sha256_file_matches_hashlib(tmp_path):
    p = tmp_path / "x.json"
    p.write_bytes(b"abc")
    assert sha256_file(p) == hashlib.sha256(b"abc").hexdigest()
