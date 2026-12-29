"""Holding several funds at chosen weights, which drift with prices and are put back now and then."""

import pandas as pd


def portfolio_returns(returns: pd.DataFrame, weights: pd.Series, rebalance_days: pd.DatetimeIndex) -> pd.Series:
    """The mix's daily returns, before trading costs.

    `returns` has a row per session and a column per fund, as fractions. `weights` is the share of the money to hold in
    each fund: one entry per column of `returns`, adding up to 1. The money starts at those weights just before the
    first session. After that the weights drift with prices, and are put back at the close of each of `rebalance_days`,
    so a rebalance first matters the session after.

    Has the same index as `returns`. Raises ValueError when a return is missing, as before a fund existed.
    """
    raise NotImplementedError
