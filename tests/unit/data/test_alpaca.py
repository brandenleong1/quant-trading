from datetime import UTC, date, datetime
from types import SimpleNamespace

import pandas as pd
import pytest
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.timeframe import TimeFrame

from quant.data.daily import NEW_YORK, DailyRequest
from quant.data.providers import alpaca

REQUEST = DailyRequest(('SPY', 'QQQ'), date(2026, 1, 2), date(2026, 1, 5))


class FakeClient:
    """Answers get_stock_bars like the SDK: a BarSet whose .df is indexed by (symbol, timestamp)."""

    def __init__(self, symbols: tuple[str, ...]) -> None:
        self.symbols = symbols
        self.requests = []

    def get_stock_bars(self, request):
        self.requests.append(request)
        scale = 1.0 if request.adjustment is Adjustment.RAW else 0.99
        index = pd.MultiIndex.from_product(
            [list(self.symbols),
             pd.to_datetime(['2026-01-02 05:00', '2026-01-05 05:00'], utc = True)],
            names = ['symbol', 'timestamp'],
        )
        return SimpleNamespace(df = pd.DataFrame({'close': [100.0 * scale] * len(index)}, index = index))


def test_daily_bars_asks_for_raw_and_adjusted_bars_from_the_feed() -> None:
    client = FakeClient(REQUEST.symbols)
    alpaca.daily_bars(client, REQUEST, 'sip')

    assert [request.adjustment for request in client.requests] == [Adjustment.RAW, Adjustment.ALL]
    for request in client.requests:
        assert request.symbol_or_symbols == ['SPY', 'QQQ']
        assert request.feed is DataFeed.SIP
        assert str(request.timeframe) == str(TimeFrame.Day)
        # the SDK sends times as naive UTC: midnight and 8 pm in New York
        assert request.start == _naive_utc(datetime(2026, 1, 2, tzinfo = NEW_YORK))
        assert request.end == _naive_utc(datetime(2026, 1, 5, 20, tzinfo = NEW_YORK))


def _naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo = None)


def test_daily_bars_stores_each_adjustment_as_the_sdk_returned_it() -> None:
    snapshot = alpaca.daily_bars(FakeClient(REQUEST.symbols), REQUEST, 'sip')

    assert (snapshot.source, snapshot.dataset, snapshot.time_column) == ('alpaca', 'daily', 'timestamp')
    assert set(snapshot.tables) == {'raw', 'all'}
    assert snapshot.tables['raw'].columns.tolist() == ['symbol', 'timestamp', 'close']
    assert snapshot.tables['all']['close'].iloc[0] == pytest.approx(99.0)
    assert snapshot.query['end'] == '2026-01-05T20:00:00-05:00'


def test_daily_bars_refuses_a_response_missing_a_symbol() -> None:
    with pytest.raises(ValueError, match = r'alpaca \(raw\) returned no rows for QQQ'):
        alpaca.daily_bars(FakeClient(('SPY', )), REQUEST, 'sip')
