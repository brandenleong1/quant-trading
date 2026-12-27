"""End-of-day prices from Tiingo's daily API, stored as the API returns them.

One table, `prices`: Tiingo's unadjusted `open`, `high`, `low`, `close`, and `volume`; the same adjusted for splits and
dividends (`adjOpen` … `adjVolume`, by the CRSP method); each day's `divCash` (paid on its ex-date) and `splitFactor`;
and our `symbol` column. Dates stay the strings Tiingo sends. The key goes in a header, never in the URL, so it can't
reach a log line or an error message.
"""

import pandas as pd
import requests

from quant.data.daily import DailyRequest, check_every_symbol
from quant.data.storage import Snapshot

PRICES_URL = 'https://api.tiingo.com/tiingo/daily/{symbol}/prices'
TIMEOUT_SECONDS = 30


def connect(api_key: str) -> requests.Session:
    session = requests.Session()
    session.headers['Authorization'] = f'Token {api_key}'
    return session


def daily_prices(session: requests.Session, request: DailyRequest) -> Snapshot:
    """The request's daily prices, one Tiingo request per symbol."""
    params = {
        'startDate': request.start.isoformat(),
        'endDate': request.through.isoformat(),
        'resampleFreq': 'daily',
        'format': 'json',
    }
    table = pd.concat([_prices(session, symbol, params) for symbol in request.symbols], ignore_index = True)
    check_every_symbol(table, request, 'tiingo')
    query = {'symbols': list(request.symbols), **params}
    return Snapshot(
        source = 'tiingo', dataset = 'daily', query = query, tables = {'prices': table}, time_column = 'date'
    )


def _prices(session: requests.Session, symbol: str, params: dict[str, str]) -> pd.DataFrame:
    response = session.get(PRICES_URL.format(symbol = symbol), params = params, timeout = TIMEOUT_SECONDS)
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list):
        raise ValueError(f'tiingo returned {rows!r} for {symbol}, not a list of daily prices')
    return pd.DataFrame(rows).assign(symbol = symbol)
