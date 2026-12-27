from datetime import date

import pytest

from quant.data.daily import DailyRequest
from quant.data.providers import tiingo

REQUEST = DailyRequest(('SPY', 'GLD'), date(2004, 11, 18), date(2004, 11, 19))


class FakeResponse:

    def __init__(self, payload) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        pass

    def json(self):
        return self.payload


class FakeSession:

    def __init__(self, payloads: dict[str, object]) -> None:
        self.payloads = payloads
        self.calls = []

    def get(self, url: str, params: dict, timeout: float) -> FakeResponse:
        self.calls.append((url, params, timeout))
        return FakeResponse(self.payloads[url.rsplit('/', 2)[-2]])


def _rows(close: float) -> list[dict]:
    return [
        {
            'date': '2004-11-18T00:00:00.000Z',
            'close': close,
            'adjClose': close * 0.5,
            'divCash': 0.0,
            'splitFactor': 1.0,
        },
        {
            'date': '2004-11-19T00:00:00.000Z',
            'close': close,
            'adjClose': close * 0.5,
            'divCash': 0.0,
            'splitFactor': 1.0,
        },
    ]


def test_connect_sends_the_key_in_a_header() -> None:
    session = tiingo.connect('not-a-real-key')
    assert session.headers['Authorization'] == 'Token not-a-real-key'


def test_daily_prices_asks_for_each_symbol_and_keeps_tiingos_rows() -> None:
    session = FakeSession({'SPY': _rows(117.0), 'GLD': _rows(44.4)})
    snapshot = tiingo.daily_prices(session, REQUEST)

    url, params, timeout = session.calls[0]
    assert url == 'https://api.tiingo.com/tiingo/daily/SPY/prices'
    assert params == {'startDate': '2004-11-18', 'endDate': '2004-11-19', 'resampleFreq': 'daily', 'format': 'json'}
    assert 'token' not in str(params).lower()
    assert timeout == tiingo.TIMEOUT_SECONDS

    prices = snapshot.tables['prices']
    assert (snapshot.source, snapshot.time_column) == ('tiingo', 'date')
    assert prices['symbol'].tolist() == ['SPY', 'SPY', 'GLD', 'GLD']
    assert prices['date'].iloc[0] == '2004-11-18T00:00:00.000Z'
    assert {'close', 'adjClose', 'divCash', 'splitFactor'} <= set(prices.columns)


def test_daily_prices_refuses_a_symbol_with_no_rows() -> None:
    with pytest.raises(ValueError, match = 'tiingo returned no rows for GLD'):
        tiingo.daily_prices(FakeSession({'SPY': _rows(117.0), 'GLD': []}), REQUEST)


def test_daily_prices_refuses_a_response_that_isnt_a_list() -> None:
    with pytest.raises(ValueError, match = 'not a list of daily prices'):
        tiingo.daily_prices(FakeSession({'SPY': {'detail': 'Not found.'}, 'GLD': []}), REQUEST)
