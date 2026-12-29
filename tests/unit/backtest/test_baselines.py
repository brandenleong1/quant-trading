import pandas as pd
import pytest

from quant.backtest.baselines import measures, returns_by_fund


def _prices() -> pd.DataFrame:
    spy = pd.DataFrame({
        'symbol': 'SPY',
        'date': ['2024-01-02', '2024-01-03', '2024-01-04'],
        'close': [100.0, 101.0, 101.0]
    })
    gld = pd.DataFrame({'symbol': 'GLD', 'date': ['2024-01-03', '2024-01-04'], 'close': [50.0, 51.0]})
    prices = pd.concat([spy, gld], ignore_index = True)
    return prices.assign(date = prices['date'] + 'T00:00:00.000Z', splitFactor = 1.0, divCash = 0.0)


def test_returns_by_fund_has_a_row_per_session_and_a_column_per_fund() -> None:
    returns = returns_by_fund(_prices())
    assert returns.columns.tolist() == ['SPY', 'GLD']
    assert returns.index.strftime('%Y-%m-%d').tolist() == ['2024-01-02', '2024-01-03', '2024-01-04']
    assert returns['SPY'].tolist() == pytest.approx([float('nan'), 0.01, 0.0], nan_ok = True)
    assert returns['GLD'].tolist() == pytest.approx([float('nan'), float('nan'), 0.02], nan_ok = True)


def test_measures_use_the_cash_rate_of_the_same_days() -> None:
    days = pd.bdate_range('2024-01-01', periods = 4)
    returns = pd.Series([0.01, -0.01, 0.02], index = days[1:])
    cash_rates = pd.Series([9.0, 0.02, 0.03, 0.04], index = days)
    result = measures(returns, cash_rates)
    expected = (returns.mean() * 252 - 0.03) / (returns.std() * 252 ** 0.5)
    assert result['sharpe_ratio'] == pytest.approx(expected)
    assert (result['worst_drawdown'], result['worst_drawdown_day']) == (pytest.approx(-0.01), '2024-01-03')
