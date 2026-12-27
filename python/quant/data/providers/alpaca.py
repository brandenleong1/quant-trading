"""Daily bars from Alpaca's market data API, stored as the SDK returns them.

Every bar is downloaded twice, as separate tables: unadjusted (`raw`) and adjusted for splits and dividends (`all`).
Alpaca's history starts in 2016. On the free Basic plan, SIP (every exchange) bars can't include the latest 15 minutes;
asking only for days that have ended in New York stays well clear of that. With `execution/alpaca_broker.py`, this is
the only module that imports alpaca.
"""

from datetime import datetime, time

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from quant.data.daily import NEW_YORK, DailyRequest, check_every_symbol
from quant.data.storage import Snapshot

ADJUSTMENTS = (Adjustment.RAW, Adjustment.ALL)


def connect(key_id: str, secret_key: str) -> StockHistoricalDataClient:
    return StockHistoricalDataClient(api_key = key_id, secret_key = secret_key)


def daily_bars(client: StockHistoricalDataClient, request: DailyRequest, feed: str) -> Snapshot:
    """The request's daily bars from `feed` (`sip` or `iex`), unadjusted and adjusted."""
    start = datetime.combine(request.start, time(), NEW_YORK)
    # Daily bars are stamped at midnight New York time; any end later that day includes the last one.
    end = datetime.combine(request.through, time(20), NEW_YORK)
    tables = {}
    for adjustment in ADJUSTMENTS:
        bars_request = StockBarsRequest(
            symbol_or_symbols = list(request.symbols),
            timeframe = TimeFrame.Day,
            start = start,
            end = end,
            adjustment = adjustment,
            feed = DataFeed(feed),
        )
        tables[adjustment.value] = _bars(client, bars_request, request)
    query = {
        'symbols': list(request.symbols),
        'timeframe': '1Day',
        'start': start.isoformat(),
        'end': end.isoformat(),
        'feed': feed,
        'adjustments': [adjustment.value for adjustment in ADJUSTMENTS],
    }
    return Snapshot(source = 'alpaca', dataset = 'daily', query = query, tables = tables, time_column = 'timestamp')


def _bars(client: StockHistoricalDataClient, bars_request: StockBarsRequest, request: DailyRequest) -> pd.DataFrame:
    bars = client.get_stock_bars(bars_request).df.reset_index()
    check_every_symbol(bars, request, f'alpaca ({bars_request.adjustment.value})')
    return bars
