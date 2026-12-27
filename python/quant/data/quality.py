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
    raise NotImplementedError


def unexplained_jumps(prices: pd.DataFrame, threshold: float, window_days: int) -> pd.DataFrame:
    """The rows of `prices` whose holder return is unusually large, up or down, for that symbol at that time.

    A return is unusually large when its size is more than `threshold` times the standard deviation of the same symbol's
    previous `window_days` returns, not counting the return being judged. A row without that many returns before it is
    never flagged.
    """
    raise NotImplementedError
