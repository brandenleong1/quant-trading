"""Data quality checks on daily prices.

Every function takes Tiingo's `prices` table: one row per symbol per day, with `symbol`, `date` (a string labelling the
session, `2024-07-01T00:00:00.000Z`), the unadjusted `open`, `high`, `low`, `close`, and `volume`, `splitFactor` (new
shares per old share, usually 1.0), and `divCash` (dividend per share on its ex-date, usually 0.0).
Each symbol's rows are together and in date order. None of them changes the table it's given.
"""

import pandas as pd


def holder_returns(prices: pd.DataFrame) -> pd.Series:
    """What a holder earned from the previous session's close to this one, as a fraction (0.01 is 1%).

    Counts splits and dividends. Has the same index as `prices`. A symbol's first row is NaN: it has no previous close.
    """

    symbol_groups = prices.groupby('symbol')
    yesterday = symbol_groups.shift(1)

    return ((prices['close'] * prices['splitFactor']) - yesterday['close'] + prices['divCash']) / yesterday['close']


def unexplained_jumps(prices: pd.DataFrame, threshold: float, window_days: int) -> pd.DataFrame:
    """The rows of `prices` whose holder return is unusually large, up or down, for that symbol at that time.

    A return is unusually large when its size is more than `threshold` times the standard deviation of the same symbol's
    previous `window_days` returns, not counting the return being judged. A row without that many returns before it is
    never flagged.
    """

    returns = holder_returns(prices)

    previous_std = returns.groupby(prices['symbol']).transform(lambda r: r.shift(1).rolling(window_days).std())

    return prices[returns.abs() > previous_std * threshold]


def session_problems(prices: pd.DataFrame, expected: pd.DatetimeIndex) -> pd.DataFrame:
    """Days a symbol should have but doesn't, and days it has but shouldn't.

    `expected` is every session of the period checked, as `quant.data.calendar.sessions` returns them. A symbol is
    expected on each one from its own first row through the last of `expected`, so a table that stops early is caught.

    Columns: `symbol`; `session`, a midnight timestamp without a time zone; and `problem`, which is 'missing' or
    'unexpected' (a row on a day the market was closed). Ordered by symbol, then session. Empty when all is well.
    """

    sessions = pd.to_datetime(prices['date'].str[:10])
    prices = prices.assign(session = sessions)[['symbol', 'session']]

    symbol_groups = prices.groupby('symbol')
    first_days = symbol_groups['session'].min()

    all_days = pd.merge(first_days.index.to_frame(index = False), pd.DataFrame({'session': expected}), how = 'cross')
    all_days = all_days[all_days['symbol'].map(first_days) <= all_days['session']]

    merged = pd.merge(
        prices, all_days, on = ['symbol', 'session'], how = 'outer', indicator = 'problem', validate = '1:1'
    )
    merged = merged[merged['problem'].isin({'left_only', 'right_only'})]
    merged['problem'] = merged['problem'].map({'left_only': 'unexpected', 'right_only': 'missing'})

    return merged


def impossible_bars(prices: pd.DataFrame) -> pd.DataFrame:
    """The rows of `prices` that can't be true, whatever the market did.

    In a possible row, `low` is above zero, `open` and `close` are between `low` and `high` (or equal to one of them),
    and `volume` is above zero, since a day without trades has no prices. A row missing any of the five is impossible.
    """

    is_missing = prices[['open', 'high', 'low', 'close', 'volume']].isna().any(axis = 1)
    is_bad_volume = prices['volume'] <= 0
    is_bad_low = prices['low'] <= 0
    is_bad_open = ~prices['open'].between(prices['low'], prices['high'])  # Implicitly check high >= low
    is_bad_close = ~prices['close'].between(prices['low'], prices['high'])

    return prices[is_missing | is_bad_volume | is_bad_low | is_bad_open | is_bad_close]
