"""Real downloads from Alpaca and Tiingo, with the keys in the keyring. Run on the experiment machine:

pytest -m live
"""

from datetime import date

import pytest

from quant import credentials
from quant.data.daily import DailyRequest
from quant.data.providers import alpaca, tiingo

pytestmark = pytest.mark.live

JANUARY_2024 = DailyRequest(('SPY', ), date(2024, 1, 1), date(2024, 1, 31))
SESSIONS_IN_JANUARY_2024 = 21  # 23 weekdays, less New Year's Day and Martin Luther King Jr. Day


def test_alpaca_returns_every_session_raw_and_adjusted() -> None:
    keys = credentials.alpaca_paper_credentials()
    snapshot = alpaca.daily_bars(alpaca.connect(keys.key_id, keys.secret_key), JANUARY_2024, 'sip')
    for name in ('raw', 'all'):
        bars = snapshot.tables[name]
        assert len(bars) == SESSIONS_IN_JANUARY_2024, name
        assert {'symbol', 'timestamp', 'open', 'high', 'low', 'close', 'volume'} <= set(bars.columns)
    assert (snapshot.tables['all']['close'] < snapshot.tables['raw']['close']).all()  # dividends since lower the past


def test_tiingo_returns_every_session_with_its_adjustments() -> None:
    snapshot = tiingo.daily_prices(tiingo.connect(credentials.tiingo_api_key()), JANUARY_2024)
    prices = snapshot.tables['prices']
    assert len(prices) == SESSIONS_IN_JANUARY_2024
    assert {'date', 'close', 'adjClose', 'divCash', 'splitFactor'} <= set(prices.columns)
