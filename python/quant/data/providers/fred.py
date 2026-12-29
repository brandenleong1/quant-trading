"""Interest rates from FRED, the Federal Reserve Bank of St. Louis's data service, stored as it returns them.

One table, `rates`: `symbol` (the FRED series), `date` (a string), and `value`, in percent per year, which is missing on
days without a quote. It needs no key.
"""

from io import StringIO

import pandas as pd
import requests

from quant.data.daily import DailyRequest, check_every_symbol
from quant.data.storage import Snapshot

CSV_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv'
TIMEOUT_SECONDS = 30


def daily_rates(session: requests.Session, request: DailyRequest) -> Snapshot:
    """The request's rates, one FRED request per series."""
    table = pd.concat([_rates(session, series, request) for series in request.symbols], ignore_index = True)
    check_every_symbol(table, request, 'fred')
    query = {'series': list(request.symbols), 'cosd': request.start.isoformat(), 'coed': request.through.isoformat()}
    return Snapshot(source = 'fred', dataset = 'daily', query = query, tables = {'rates': table}, time_column = 'date')


def _rates(session: requests.Session, series: str, request: DailyRequest) -> pd.DataFrame:
    params = {'id': series, 'cosd': request.start.isoformat(), 'coed': request.through.isoformat()}
    response = session.get(CSV_URL, params = params, timeout = TIMEOUT_SECONDS)
    response.raise_for_status()
    table = pd.read_csv(StringIO(response.text))
    if table.columns.tolist() != ['observation_date', series]:
        raise ValueError(f'fred returned the columns {table.columns.tolist()} for {series}, not its dates and values')
    return table.set_axis(['date', 'value'], axis = 1).assign(symbol = series)[['symbol', 'date', 'value']]
