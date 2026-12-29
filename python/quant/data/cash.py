"""What cash earned: the 3-month US Treasury yield, the usual stand-in for a return without risk."""

import pandas as pd

MAX_QUOTE_AGE = pd.Timedelta(days = 7)


def annual_cash_rates(rates: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """The yearly rate, as a fraction, that cash held over each of `days` was earning.

    `rates` is FRED's `rates` table for one series. Each day gets the latest quote from before it, since the money was
    set aside before the day began. Raises ValueError when that quote is over a week old, or there is none.
    """
    quotes = rates.dropna(subset = 'value')
    quotes = pd.DataFrame({'quoted': pd.to_datetime(quotes['date']), 'rate': quotes['value'] / 100})
    sessions = pd.DataFrame({'day': days.astype(quotes['quoted'].dtype)})
    known = pd.merge_asof(sessions, quotes, left_on = 'day', right_on = 'quoted', allow_exact_matches = False)
    is_fresh = known['day'] - known['quoted'] <= MAX_QUOTE_AGE
    if not is_fresh.all():
        raise ValueError(f"no cash rate from the week before {known.loc[~is_fresh, 'day'].iloc[0].date()}")
    return pd.Series(known['rate'].to_numpy(), index = days)
