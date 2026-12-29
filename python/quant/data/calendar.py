"""The days US stocks and ETFs trade: the New York Stock Exchange's sessions, without holidays and special closures."""

from datetime import date

import exchange_calendars
import pandas as pd


def sessions(start: date, through: date) -> pd.DatetimeIndex:
    """Every session from `start` through `through`, both included, as midnight timestamps without a time zone."""
    calendar = exchange_calendars.get_calendar('XNYS', start = start.isoformat(), end = through.isoformat())
    return pd.DatetimeIndex(calendar.sessions, freq = None)


def month_ends(days: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last of `days` in each month."""
    months = days.to_period('M')
    return days[~months.duplicated(keep = 'last')]
