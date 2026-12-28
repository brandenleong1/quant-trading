"""Compares the two sources' unadjusted daily prices, to find days when one of them is wrong or missing.

Tiingo's `prices` table labels a day with a string, `2024-07-01T00:00:00.000Z`. Alpaca's `raw` table stamps it with the
moment the day began in New York, in UTC: `2024-07-01 04:00:00+00:00` in summer, 05:00 in winter. What they share is the
session: the New York calendar day. Neither function changes the tables it's given.
"""

import pandas as pd


def compare_sources(tiingo: pd.DataFrame, alpaca: pd.DataFrame) -> pd.DataFrame:
    """Both sources side by side: a row per symbol and session that either has, ordered by symbol, then session.

    Covers only the period both tables cover: from the later of their first sessions to the earlier of their last ones.

    Columns: `symbol`; `session`, the New York day as a midnight timestamp without a time zone; `close_tiingo`,
    `close_alpaca`, `volume_tiingo`, and `volume_alpaca`, NaN where a source has no row; and `found_in`, which is
    'both', 'tiingo', or 'alpaca'.
    """
    raise NotImplementedError


def disagreements(comparison: pd.DataFrame, max_close_gap_usd: float, max_volume_gap: float) -> pd.DataFrame:
    """The rows of `comparison` that both sources have, but whose closes or volumes are too far apart.

    The closes may differ by up to `max_close_gap_usd`, and the volumes by up to `max_volume_gap`, a fraction of the
    larger one. A gap of exactly the maximum is allowed.
    """
    raise NotImplementedError
