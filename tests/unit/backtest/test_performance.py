import math

import pandas as pd
import pytest

from quant.backtest.performance import annual_return, annual_volatility, drawdowns, sharpe_ratio, total_return


def _returns(*values: float) -> pd.Series:
    return pd.Series(values, index = pd.bdate_range('2024-01-01', periods = len(values)))


# --- total_return ---


def test_total_return_up_and_down_ten_percent_loses_one() -> None:
    assert total_return(_returns(0.10, -0.10)) == pytest.approx(-0.01)


def test_total_return_doubling_is_one() -> None:
    assert total_return(_returns(0.25, 0.60)) == pytest.approx(1.0)


# --- annual_return ---


def test_annual_return_of_exactly_one_year_is_its_total() -> None:
    returns = _returns(*[0.001] * 252)
    assert annual_return(returns) == pytest.approx(1.001 ** 252 - 1)


def test_annual_return_doubling_in_eight_years_is_about_nine_percent() -> None:
    daily = 2 ** (1 / (8 * 252)) - 1
    assert annual_return(_returns(*[daily] * (8 * 252))) == pytest.approx(0.0905, abs = 0.0001)


def test_annual_return_of_half_a_year_is_scaled_up() -> None:
    assert annual_return(_returns(0.10, *[0.0] * 125)) == pytest.approx(0.21)


# --- annual_volatility ---


def test_annual_volatility_scales_with_the_square_root_of_time() -> None:
    returns = _returns(0.01, -0.01, 0.01, -0.01)
    assert annual_volatility(returns) == pytest.approx(returns.std() * math.sqrt(252))


def test_annual_volatility_of_steady_growth_is_zero() -> None:
    assert annual_volatility(_returns(0.01, 0.01, 0.01)) == pytest.approx(0.0)


# --- drawdowns ---


def test_drawdowns_match_the_worked_example() -> None:
    """Money of 100, 120, 90, 110, 130: the drawdown is from 120 until 130 passes it."""
    returns = _returns(120 / 100 - 1, 90 / 120 - 1, 110 / 90 - 1, 130 / 110 - 1)
    result = drawdowns(returns)
    assert result.tolist() == pytest.approx([0.0, -30 / 120, -10 / 120, 0.0])
    assert result.index.equals(returns.index)


def test_drawdowns_count_a_loss_on_the_first_day() -> None:
    assert drawdowns(_returns(-0.10, 0.05)).tolist() == pytest.approx([-0.10, 0.9 * 1.05 - 1])


def test_drawdowns_do_not_know_the_future() -> None:
    returns = _returns(0.10, -0.05, 0.02)
    longer = pd.concat([returns, pd.Series([5.0], index = [pd.Timestamp('2024-02-01')])])
    pd.testing.assert_series_equal(drawdowns(longer).iloc[:3], drawdowns(returns), check_freq = False)


# --- sharpe_ratio ---


def test_sharpe_ratio_matches_a_hand_worked_example() -> None:
    """Daily returns average 0.1%, so 25.2% a year; cash pays 2%."""
    returns = _returns(0.011, -0.009, 0.011, -0.009)
    volatility = returns.std() * math.sqrt(252)
    assert sharpe_ratio(returns, annual_cash_rate = 0.02) == pytest.approx((0.252 - 0.02) / volatility)


def test_sharpe_ratio_is_negative_when_cash_did_better() -> None:
    assert sharpe_ratio(_returns(0.001, -0.001, 0.001, -0.001), annual_cash_rate = 0.05) < 0
