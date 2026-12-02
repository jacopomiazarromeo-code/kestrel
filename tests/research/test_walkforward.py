import datetime as dt

import numpy as np

from kestrel.research.walkforward import walk_forward_folds, validation_split

H4 = 4 * 3600 * 1000


def ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


def bars(start, end):
    return np.arange(ms(*start), ms(*end), H4)


def test_oos_year_splits_into_four_calendar_quarters_covering_every_bar_once():
    ts = bars((2018, 1, 1), (2021, 1, 1))
    folds = walk_forward_folds(ts, ms(2020, 1, 1), ms(2021, 1, 1))
    assert len(folds) == 4
    tested = np.concatenate([f.test_idx for f in folds])
    expected = np.flatnonzero((ts >= ms(2020, 1, 1)) & (ts < ms(2021, 1, 1)))
    np.testing.assert_array_equal(tested, expected)
    q2 = folds[1]
    assert ts[q2.test_idx[0]] == ms(2020, 4, 1)
    assert ts[q2.test_idx[-1]] == ms(2020, 7, 1) - H4


def test_training_stops_embargo_bars_before_the_test_block():
    ts = bars((2018, 1, 1), (2021, 1, 1))
    for f in walk_forward_folds(ts, ms(2020, 1, 1), ms(2021, 1, 1), embargo_bars=6):
        assert f.train_idx.max() + 6 < f.test_idx.min()
        assert f.test_idx.min() - f.train_idx.max() == 7  # 6 dropped bars in between


def test_training_window_expands_and_starts_at_the_beginning():
    ts = bars((2018, 1, 1), (2021, 1, 1))
    folds = walk_forward_folds(ts, ms(2020, 1, 1), ms(2021, 1, 1))
    assert all(f.train_idx[0] == 0 for f in folds)
    sizes = [len(f.train_idx) for f in folds]
    assert sizes == sorted(sizes) and len(set(sizes)) == 4


def test_no_fold_trains_on_any_bar_at_or_after_its_test_start():
    ts = bars((2018, 1, 1), (2021, 1, 1))
    for f in walk_forward_folds(ts, ms(2020, 1, 1), ms(2021, 1, 1)):
        assert ts[f.train_idx].max() < ts[f.test_idx].min()


def test_validation_split_is_the_last_fifth_of_training_in_time():
    train = np.arange(100)
    fit, val = validation_split(train, 0.2)
    np.testing.assert_array_equal(fit, np.arange(80))
    np.testing.assert_array_equal(val, np.arange(80, 100))
