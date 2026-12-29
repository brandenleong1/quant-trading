"""The baselines every strategy has to beat: holding SPY, and holding every fund in equal shares."""

import pandas as pd

from quant.backtest.performance import annual_return, annual_volatility, drawdowns, sharpe_ratio, total_return
from quant.backtest.rebalancing import portfolio_returns
from quant.data.calendar import month_ends
from quant.data.quality import holder_returns

EQUAL_WEIGHT = 'Equal weight'


def returns_by_fund(prices: pd.DataFrame) -> pd.DataFrame:
    """Daily holder returns with a row per session and a column per fund, in the order the funds appear in `prices`.

    `prices` is Tiingo's table. A fund's column is NaN through its first session, which has no return yet.
    """
    table = pd.DataFrame({
        'session': pd.to_datetime(prices['date'].str[:10]),
        'symbol': prices['symbol'],
        'holder_return': holder_returns(prices),
    })
    by_fund = table.pivot(index = 'session', columns = 'symbol', values = 'holder_return')
    return by_fund[prices['symbol'].unique()].rename_axis(columns = None)


def equal_weight_returns(returns: pd.DataFrame) -> pd.Series:
    """Holding every fund in `returns` in equal shares, put back at each month's last close. Before trading costs."""
    weights = pd.Series(1 / len(returns.columns), index = returns.columns)
    return portfolio_returns(returns, weights, month_ends(pd.DatetimeIndex(returns.index)))


def measures(returns: pd.Series, cash_rates: pd.Series) -> dict[str, float | str]:
    """The performance measures of one series of daily returns. `cash_rates` covers at least the same days."""
    falls = drawdowns(returns)
    return {
        'total_return': total_return(returns),
        'annual_return': annual_return(returns),
        'annual_volatility': annual_volatility(returns),
        'sharpe_ratio': sharpe_ratio(returns, annual_cash_rate = cash_rates.loc[returns.index].mean()),
        'worst_drawdown': falls.min(),
        'worst_drawdown_day': f'{falls.idxmin():%Y-%m-%d}',
        'first_return': f'{returns.index[0]:%Y-%m-%d}',
        'last_return': f'{returns.index[-1]:%Y-%m-%d}',
    }
