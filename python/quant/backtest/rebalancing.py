"""Holding several funds at chosen weights, which drift with prices and are put back now and then."""

import numpy as np
import pandas as pd


def portfolio_returns(returns: pd.DataFrame, weights: pd.Series, rebalance_days: pd.DatetimeIndex) -> pd.Series:
    """The mix's daily returns, before trading costs.

    `returns` has a row per session and a column per fund, as fractions. `weights` is the share of the money to hold in
    each fund, adding up to 1; a fund it doesn't list isn't held. The money starts at those weights just before the
    first session. After that the weights drift with prices, and are put back at the close of each of `rebalance_days`,
    so a rebalance first matters the session after.

    Has the same index as `returns`. Raises KeyError when `weights` lists a fund that `returns` doesn't have, ValueError
    when `weights` contains any negative or NaN entries, or doesn't sum to 1, and ValueError when a listed fund's return
    is missing, as before the fund existed.
    """

    if not np.isclose(weights.sum(), 1.0):
        raise ValueError('[weights] must have entries that sum to 1')

    if (weights < 0).any() or weights.isna().any():
        raise ValueError('[weights] must only have non-negative entries')

    portfolio = weights

    returns = returns[weights.index]  # Align

    if returns.isna().any(axis = None):
        raise ValueError('[returns] contains a NaN entry')

    total_returns = [0.0 for _ in range(len(returns))]

    for idx, (date, row) in enumerate(returns.iterrows()):
        total_before = portfolio.sum()

        portfolio = portfolio * (1 + row)

        total_after = portfolio.sum()

        total_returns[idx] = (total_after / total_before) - 1

        if date in rebalance_days:
            portfolio = total_after * weights

    return pd.Series(total_returns, index = returns.index)
