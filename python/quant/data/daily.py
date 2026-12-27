"""Daily data requests: which symbols, and which New York calendar days."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

NEW_YORK = ZoneInfo('America/New_York')


@dataclass(frozen = True)
class DailyRequest:
    """Daily data for `symbols`, for each New York day from `start` through `through`, both included."""

    symbols: tuple[str, ...]
    start: date
    through: date

    def __post_init__(self) -> None:
        if not self.symbols:
            raise ValueError('symbols must name at least one symbol')
        if self.start > self.through:
            raise ValueError(f'start must be on or before through, got {self.start} after {self.through}')


def last_full_day(now: datetime) -> date:
    """The last New York calendar day that has ended at `now`: yesterday, in New York.

    Providers correct a day's prices into the evening (Tiingo until 8 pm New York time), so today is never asked for.
    """
    if now.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    return now.astimezone(NEW_YORK).date() - timedelta(days = 1)


def check_every_symbol(table: pd.DataFrame, request: DailyRequest, source: str) -> None:
    """Raises when `table` has no rows for one of the request's symbols: a symbol missing in silence biases results."""
    returned = set(table['symbol']) if 'symbol' in table.columns else set()
    missing = [symbol for symbol in request.symbols if symbol not in returned]
    if missing:
        raise ValueError(
            f"{source} returned no rows for {', '.join(missing)} between {request.start} and {request.through}; "
            "check the symbols and the dates"
        )
