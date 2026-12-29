from datetime import date

import pytest

from quant.data.calendar import month_ends, sessions


def test_weekends_and_holidays_are_not_sessions() -> None:
    days = sessions(date(2024, 7, 3), date(2024, 7, 8)).strftime('%Y-%m-%d').tolist()
    assert days == ['2024-07-03', '2024-07-05', '2024-07-08']  # not the 4th, nor the weekend


@pytest.mark.parametrize(
    'closed',
    [
        date(2001, 9, 11),  # the attacks
        date(2012, 10, 29),  # Hurricane Sandy
        date(2025, 1, 9),  # President Carter's day of mourning
    ],
)
def test_special_closures_are_not_sessions(closed: date) -> None:
    month = sessions(closed.replace(day = 1), closed.replace(day = 28))
    assert closed not in month.date


def test_sessions_line_up_with_the_other_tables() -> None:
    days = sessions(date(2024, 1, 2), date(2024, 1, 5))
    assert days.tz is None
    assert (days == days.normalize()).all()


def test_the_calendar_reaches_back_to_spys_first_day() -> None:
    assert len(sessions(date(1993, 1, 29), date(2026, 12, 24))) == 8535


def test_month_ends_are_the_last_sessions_of_each_month() -> None:
    days = sessions(date(2024, 2, 15), date(2024, 4, 10))
    ends = month_ends(days).strftime('%Y-%m-%d').tolist()
    assert ends == ['2024-02-29', '2024-03-28', '2024-04-10']  # Good Friday was 29 March
