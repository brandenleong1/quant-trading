import pandas as pd
import pytest

from quant.data.quality import holder_returns, unexplained_jumps


def _prices(symbol: str, closes: list[float], splits: dict | None = None, dividends: dict | None = None):
    """One symbol's table; `splits` and `dividends` map a row number to that day's value."""
    rows = range(len(closes))
    return pd.DataFrame({
        'symbol': symbol,
        'date': pd.bdate_range('2024-01-01', periods = len(closes)),
        'close': closes,
        'splitFactor': [(splits or {}).get(row, 1.0) for row in rows],
        'divCash': [(dividends or {}).get(row, 0.0) for row in rows],
    })


def _wobbling(size: float, days: int, start: float = 100.0) -> list[float]:
    """Closes that move by about `size` (a fraction) each day, alternately up and down."""
    closes = [start]
    for day in range(days):
        closes.append(closes[-1] * (1 + size if day % 2 == 0 else 1 - size))
    return closes


# --- holder_returns ---


def test_a_plain_move_is_a_fraction_of_the_previous_close() -> None:
    assert holder_returns(_prices('SPY', [200.0, 204.0])).iloc[1] == pytest.approx(0.02)


def test_a_split_is_not_a_loss() -> None:
    assert holder_returns(_prices('SPY', [100.0, 51.0], splits = {1: 2.0})).iloc[1] == pytest.approx(0.02)


def test_a_dividend_counts_as_earned() -> None:
    assert holder_returns(_prices('SPY', [100.0, 99.5], dividends = {1: 1.0})).iloc[1] == pytest.approx(0.005)


def test_each_symbol_starts_afresh() -> None:
    prices = pd.concat([_prices('SPY', [600.0, 606.0]), _prices('GLD', [44.0, 44.44])], ignore_index = True)
    returns = holder_returns(prices)
    assert returns.isna().tolist() == [True, False, True, False]
    assert returns.dropna().tolist() == pytest.approx([0.01, 0.01])


# --- unexplained_jumps ---


def test_a_bad_price_is_flagged() -> None:
    closes = _wobbling(0.01, days = 30)
    closes.append(closes[-1] * 1.20)
    assert unexplained_jumps(_prices('SPY', closes), threshold = 6, window_days = 20).index.tolist() == [31]


def test_a_drop_is_flagged_too() -> None:
    closes = _wobbling(0.01, days = 30)
    closes.append(closes[-1] * 0.80)
    assert unexplained_jumps(_prices('SPY', closes), threshold = 6, window_days = 20).index.tolist() == [31]


def test_a_split_explains_a_drop() -> None:
    closes = _wobbling(0.01, days = 30)
    closes.append(closes[-1] / 2)
    assert unexplained_jumps(_prices('SPY', closes, splits = {31: 2.0}), threshold = 6, window_days = 20).empty


def test_big_is_relative_to_each_symbol() -> None:
    """The same 3% move is ordinary for a volatile fund and an alarm for a quiet one."""
    volatile, quiet = _wobbling(0.015, days = 30), _wobbling(0.001, days = 30)
    volatile.append(volatile[-1] * 1.03)
    quiet.append(quiet[-1] * 1.03)
    prices = pd.concat([_prices('QQQ', volatile), _prices('BIL', quiet)], ignore_index = True)
    assert unexplained_jumps(prices, threshold = 6, window_days = 20)['symbol'].tolist() == ['BIL']


def test_a_jump_does_not_hide_itself() -> None:
    """With 20 returns, one that counts towards its own deviation can never be more than about 4.3 of them away."""
    closes = _wobbling(0.01, days = 20)
    closes.append(closes[-1] * 10)
    assert unexplained_jumps(_prices('SPY', closes), threshold = 6, window_days = 20).index.tolist() == [21]


def test_a_row_without_a_full_window_is_not_judged() -> None:
    closes = _wobbling(0.01, days = 10)
    closes.append(closes[-1] * 1.20)
    assert unexplained_jumps(_prices('SPY', closes), threshold = 6, window_days = 20).empty


def test_later_prices_do_not_change_earlier_verdicts() -> None:
    closes = _wobbling(0.01, days = 30)
    closes.append(closes[-1] * 1.20)
    wild_future = closes + _wobbling(0.30, days = 30, start = closes[-1])
    before = unexplained_jumps(_prices('SPY', closes), threshold = 6, window_days = 20)
    after = unexplained_jumps(_prices('SPY', wild_future), threshold = 6, window_days = 20)
    assert after.index[after.index <= 31].tolist() == before.index.tolist() == [31]


def test_the_table_is_returned_as_given_and_not_changed() -> None:
    closes = _wobbling(0.01, days = 30)
    closes.append(closes[-1] * 1.20)
    prices = _prices('SPY', closes)
    original = prices.copy()
    flagged = unexplained_jumps(prices, threshold = 6, window_days = 20)
    pd.testing.assert_frame_equal(prices, original)
    pd.testing.assert_frame_equal(flagged, original.loc[[31]])
