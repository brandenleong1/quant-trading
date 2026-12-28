"""How well holding something went: growth, volatility, drawdown, and the Sharpe ratio.

Every function takes one series of daily returns as fractions (0.01 is 1%), in date order, with nothing missing. (Drop
the first day of `holder_returns`, which is NaN.) Results are fractions too, and a year is 252 trading days.
"""

import pandas as pd

DAYS_PER_YEAR = 252


def total_return(returns: pd.Series) -> float:
    """What was earned over the whole period, as a fraction of the starting money: 1.0 means it doubled."""

    return (returns + 1).prod() - 1


def annual_return(returns: pd.Series) -> float:
    """The steady yearly return that would have given the same total (the compound annual growth rate, CAGR)."""

    return (total_return(returns) + 1) ** (DAYS_PER_YEAR / (len(returns))) - 1


def annual_volatility(returns: pd.Series) -> float:
    """The standard deviation of the daily returns, scaled to a year."""

    return returns.std() * (DAYS_PER_YEAR ** 0.5)


def drawdowns(returns: pd.Series) -> pd.Series:
    """How far below its highest value so far the money is at the end of each day, as a fraction of that high.

    Zero at a new high and negative below it: -0.25 is 25% down. Has the same index as `returns`. The starting money
    counts as a high, so a loss on the first day is a drawdown.
    """

    currs = (returns + 1).cumprod()
    peaks = currs.cummax().clip(lower = 1)

    return (currs - peaks) / peaks


def sharpe_ratio(returns: pd.Series, annual_cash_rate: float) -> float:
    """The average return above cash, scaled to a year, divided by the annual volatility.

    The average is the plain mean of the daily returns times 252, not the compound rate. `annual_cash_rate` is what cash
    paid over the period, as a yearly fraction.
    """

    avg_return = returns.mean() * DAYS_PER_YEAR

    return (avg_return - annual_cash_rate) / annual_volatility(returns)
