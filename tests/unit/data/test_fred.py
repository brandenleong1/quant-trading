from datetime import date

import pytest

from quant.data.daily import DailyRequest
from quant.data.providers import fred

REQUEST = DailyRequest(('DGS3MO', ), date(2026, 12, 23), date(2026, 12, 25))


class FakeSession:

    def __init__(self, text: str) -> None:
        self.text = text
        self.params = None

    def get(self, url: str, params: dict, timeout: float) -> 'FakeSession':
        self.params = params
        return self

    def raise_for_status(self) -> None:
        pass


def test_daily_rates_keeps_every_day_including_those_without_a_quote() -> None:
    session = FakeSession('observation_date,DGS3MO\n2026-12-23,4.46\n2026-12-24,4.46\n2026-12-25,\n')
    snapshot = fred.daily_rates(session, REQUEST)
    rates = snapshot.tables['rates']
    assert session.params == {'id': 'DGS3MO', 'cosd': '2026-12-23', 'coed': '2026-12-25'}
    assert rates['date'].tolist() == ['2026-12-23', '2026-12-24', '2026-12-25']
    assert rates['value'].isna().tolist() == [False, False, True]
    assert (rates['symbol'] == 'DGS3MO').all()


def test_daily_rates_refuses_a_page_that_isnt_the_series() -> None:
    with pytest.raises(ValueError, match = 'not its dates and values'):
        fred.daily_rates(FakeSession('<html>\nerror\n'), REQUEST)
