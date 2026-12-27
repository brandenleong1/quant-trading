"""Data quality checks on daily prices.

Every function takes Tiingo's `prices` table: one row per symbol per day, with `symbol`, `date`, the unadjusted `close`,
`splitFactor` (new shares per old share, usually 1.0), and `divCash` (dividend per share on its ex-date, usually 0.0).
Each symbol's rows are together and in date order. None of them changes the table it's given.
"""

import pandas as pd


def holder_returns(prices: pd.DataFrame) -> pd.Series:
    """What a holder earned from the previous session's close to this one, as a fraction (0.01 is 1%).

    Counts splits and dividends. Has the same index as `prices`. A symbol's first row is NaN: it has no previous close.
    """

    symbol_groups = prices.groupby("symbol")
    yesterday = symbol_groups.shift(1)

    return ((prices["close"] * prices["splitFactor"]) - yesterday["close"] + prices["divCash"]) / yesterday["close"]


def unexplained_jumps(prices: pd.DataFrame, threshold: float, window_days: int) -> pd.DataFrame:
    """The rows of `prices` whose holder return is unusually large, up or down, for that symbol at that time.

    A return is unusually large when its size is more than `threshold` times the standard deviation of the same symbol's
    previous `window_days` returns, not counting the return being judged. A row without that many returns before it is
    never flagged.
    """

    returns = holder_returns(prices)

    symbol_groups = returns.groupby(prices["symbol"])
    yesterday = symbol_groups.shift(1)
    rolling_std = yesterday.transform(lambda r: r.rolling(window_days).std())

    return prices[returns.abs() > rolling_std * threshold]
