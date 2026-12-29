"""Compares the two sources' unadjusted daily prices, to find days when one of them is wrong or missing.

Tiingo's `prices` table labels a day with a string, `2024-07-01T00:00:00.000Z`. Alpaca's `raw` table stamps it with the
moment the day began in New York, in UTC: `2024-07-01 04:00:00+00:00` in summer, 05:00 in winter. What they share is the
session: the New York calendar day. Neither function changes the tables it's given.
"""

import numpy as np
import pandas as pd


def compare_sources(tiingo: pd.DataFrame, alpaca: pd.DataFrame) -> pd.DataFrame:
    """Both sources side by side: a row per symbol and session that either has, ordered by symbol, then session.

    Covers only the period both tables cover: from the later of their first sessions to the earlier of their last ones.

    Columns: `symbol`; `session`, the New York day as a midnight timestamp without a time zone; `close_tiingo`,
    `close_alpaca`, `volume_tiingo`, and `volume_alpaca`, NaN where a source has no row; and `found_in`, which is
    'both', 'tiingo', or 'alpaca'.
    """

    tiingo_date = pd.to_datetime(tiingo['date'].str[:10])
    alpaca_date = alpaca['timestamp'].dt.tz_convert('America/New_York').dt.tz_localize(None)

    rows = ['symbol', 'session', 'close', 'volume']
    tiingo = tiingo.assign(session = tiingo_date)[rows]
    alpaca = alpaca.assign(session = alpaca_date)[rows]

    first_session = max(tiingo['session'].min(), alpaca['session'].min())
    last_session = min(tiingo['session'].max(), alpaca['session'].max())

    merged = pd.merge(
        tiingo,
        alpaca,
        on = ['symbol', 'session'],
        how = 'outer',
        suffixes = ('_tiingo', '_alpaca'),
        indicator = 'found_in',
        validate = '1:1'
    )
    merged = merged[merged['session'].between(first_session, last_session)]
    merged['found_in'] = merged['found_in'].map({'left_only': 'tiingo', 'right_only': 'alpaca', 'both': 'both'})

    return merged


def disagreements(comparison: pd.DataFrame, max_close_gap_usd: float, max_volume_gap: float) -> pd.DataFrame:
    """The rows of `comparison` that both sources have, but whose closes or volumes are too far apart.

    The closes may differ by up to `max_close_gap_usd`, and the volumes by up to `max_volume_gap`, a fraction of the
    larger one. A gap of exactly the maximum is allowed.
    """

    volumes = comparison[['volume_tiingo', 'volume_alpaca']]
    max_volume = volumes.max(axis = 1)
    min_volume = volumes.min(axis = 1)

    def greater_than(a: pd.Series, b: float) -> pd.Series:
        return (a > b) & ~np.isclose(a, b)

    close_gap_too_large = greater_than((comparison['close_tiingo'] - comparison['close_alpaca']).abs(),
                                       max_close_gap_usd)
    volume_gap_too_large = greater_than((max_volume - min_volume) / max_volume, max_volume_gap)

    return comparison[close_gap_too_large | volume_gap_too_large]
