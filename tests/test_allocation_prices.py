"""Price loading for the allocation study. The fetcher is injected, so no test
here touches the network - the same reason `MarketFeed` takes its exchange.
"""
import pytest

from kestrel.allocation.prices import PriceStore, align


def test_series_are_aligned_on_the_months_they_share():
    # A runs Jan-Mar, B runs Feb-Apr, so only Feb and Mar are shared and only
    # one return can be formed: March. A is 99/110-1, B is 55/50-1.
    months, rows = align({
        "A": {"2020-01": 100.0, "2020-02": 110.0, "2020-03": 99.0},
        "B": {"2020-02": 50.0, "2020-03": 55.0, "2020-04": 60.0},
    }, order=("A", "B"))

    assert months == ["2020-03"]
    assert rows == [pytest.approx((-0.1, 0.1))]


def test_a_series_is_fetched_once_and_then_read_from_disk(tmp_path):
    calls = []

    def fetcher(symbol):
        calls.append(symbol)
        return {"2020-01": 1.0, "2020-02": 2.0}

    store = PriceStore(tmp_path, fetcher=fetcher)
    first = store.monthly_adjusted("VFINX")
    second = store.monthly_adjusted("VFINX")

    assert first == second
    assert calls == ["VFINX"]

    # A brand new store over the same directory must still not re-fetch: a
    # backtest that silently depends on a network call cannot be reproduced.
    assert PriceStore(tmp_path, fetcher=fetcher).monthly_adjusted("VFINX") == first
    assert calls == ["VFINX"]
