import pandas as pd
import pytest

from quant.backtest.rebalancing import portfolio_returns

DAYS = pd.DatetimeIndex(['2024-01-02', '2024-01-03', '2024-01-04', '2024-01-05'])
HALF_EACH = pd.Series({'A': 0.5, 'B': 0.5})
NEVER = pd.DatetimeIndex([])


def _returns(a: list[float], b: list[float]) -> pd.DataFrame:
    return pd.DataFrame({'A': a, 'B': b}, index = DAYS[:len(a)])


def test_the_first_day_is_the_weighted_average() -> None:
    result = portfolio_returns(_returns([0.20], [-0.10]), HALF_EACH, NEVER)
    assert result.tolist() == pytest.approx([0.05])


def test_without_rebalancing_the_weights_drift() -> None:
    """Money of 60 and 45 becomes 54 and 49.50: 105 to 103.50."""
    result = portfolio_returns(_returns([0.20, -0.10], [-0.10, 0.10]), HALF_EACH, NEVER)
    assert result.tolist() == pytest.approx([0.05, 103.5 / 105 - 1])


def test_after_rebalancing_the_weights_are_back() -> None:
    """Money of 52.50 in each becomes 47.25 and 57.75: 105 to 105."""
    result = portfolio_returns(_returns([0.20, -0.10], [-0.10, 0.10]), HALF_EACH, DAYS[:1])
    assert result.tolist() == pytest.approx([0.05, 0.0])


def test_the_weights_drift_again_after_a_rebalance() -> None:
    returns = _returns([0.20, 0.20, -0.10], [-0.10, -0.10, 0.10])
    result = portfolio_returns(returns, HALF_EACH, DAYS[:1])
    assert result.tolist() == pytest.approx([0.05, 0.05, 103.5 / 105 - 1])


def test_rebalancing_every_day_is_the_weighted_average_every_day() -> None:
    returns = _returns([0.01, -0.02, 0.03, 0.00], [0.00, 0.04, -0.01, 0.02])
    weights = pd.Series({'A': 0.25, 'B': 0.75})
    result = portfolio_returns(returns, weights, DAYS)
    assert result.tolist() == pytest.approx((0.25 * returns['A'] + 0.75 * returns['B']).tolist())
    assert result.index.equals(returns.index)


def test_weights_are_matched_by_name_not_position() -> None:
    result = portfolio_returns(_returns([0.10], [0.00]), pd.Series({'B': 0.75, 'A': 0.25}), NEVER)
    assert result.tolist() == pytest.approx([0.025])


def test_later_returns_do_not_change_earlier_ones() -> None:
    returns = _returns([0.01, -0.02, 0.03, 0.00], [0.00, 0.04, -0.01, 0.02])
    altered = returns.copy()
    altered.iloc[2:] = 0.5
    before = portfolio_returns(returns, HALF_EACH, DAYS[1:2])
    after = portfolio_returns(altered, HALF_EACH, DAYS[1:2])
    assert before.iloc[:2].tolist() == pytest.approx(after.iloc[:2].tolist())


def test_a_missing_return_is_an_error() -> None:
    with pytest.raises(ValueError):
        portfolio_returns(_returns([0.01, 0.01], [float('nan'), 0.01]), HALF_EACH, NEVER)


def test_a_fund_without_a_weight_is_not_held() -> None:
    result = portfolio_returns(_returns([0.10, 0.20], [0.50, 0.50]), pd.Series({'A': 1.0}), DAYS[:1])
    assert result.tolist() == pytest.approx([0.10, 0.20])


def test_a_missing_return_of_a_fund_not_held_does_not_matter() -> None:
    result = portfolio_returns(_returns([0.10], [float('nan')]), pd.Series({'A': 1.0}), NEVER)
    assert result.tolist() == pytest.approx([0.10])


def test_a_weight_for_an_unknown_fund_is_an_error() -> None:
    """Dropping it would quietly leave part of the money out."""
    with pytest.raises(KeyError):
        portfolio_returns(_returns([0.10], [0.00]), pd.Series({'A': 0.5, 'C': 0.5}), NEVER)


@pytest.mark.parametrize(
    'weights',
    [
        {
            'A': 0.5,
            'B': 0.4
        },  # a tenth of the money is nowhere
        {
            'A': 0.6,
            'B': 0.6
        },  # more than there is
        {
            'A': 1.5,
            'B': -0.5
        },  # adds up to 1, but bets against B
        {
            'A': 1.0,
            'B': float('nan')
        },
    ],
)
def test_impossible_weights_are_an_error(weights: dict[str, float]) -> None:
    with pytest.raises(ValueError, match = 'weights'):
        portfolio_returns(_returns([0.10], [0.00]), pd.Series(weights), NEVER)


def test_weights_may_miss_one_by_a_rounding_error() -> None:
    tenths = pd.Series(0.1, index = list('ABCDEFGHIJ'))  # adds up to 0.9999999999999999
    returns = pd.DataFrame(0.02, index = DAYS[:1], columns = tenths.index)
    assert portfolio_returns(returns, tenths, NEVER).tolist() == pytest.approx([0.02])
