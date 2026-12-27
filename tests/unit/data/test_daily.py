from datetime import UTC, date, datetime

import pandas as pd
import pytest

from quant.data.daily import DailyRequest, check_every_symbol, last_full_day


@pytest.mark.parametrize(
    ('now', 'expected'),
    [
        (datetime(2026, 12, 27, 3, 0, tzinfo = UTC), date(2026, 12, 25)),  # 10 pm on the 26th in New York
        (datetime(2026, 12, 27, 6, 0, tzinfo = UTC), date(2026, 12, 26)),  # 1 am on the 27th in New York
        (datetime(2026, 7, 1, 3, 59, tzinfo = UTC), date(2026, 6, 29)),  # summer time: 11:59 pm on June 30th
    ],
)
def test_last_full_day_is_yesterday_in_new_york(now: datetime, expected: date) -> None:
    assert last_full_day(now) == expected


def test_last_full_day_refuses_a_naive_time() -> None:
    with pytest.raises(ValueError, match = 'timezone-aware'):
        last_full_day(datetime(2026, 12, 27, 3, 0))


def test_request_refuses_a_start_after_through() -> None:
    with pytest.raises(ValueError, match = 'on or before'):
        DailyRequest(('SPY', ), date(2026, 2, 1), date(2026, 1, 1))


def test_check_every_symbol_names_the_missing_ones() -> None:
    request = DailyRequest(('SPY', 'QQQ', 'GLD'), date(2026, 1, 2), date(2026, 1, 30))
    table = pd.DataFrame({'symbol': ['SPY'], 'close': [600.0]})
    with pytest.raises(ValueError, match = 'no rows for QQQ, GLD'):
        check_every_symbol(table, request, 'alpaca')
