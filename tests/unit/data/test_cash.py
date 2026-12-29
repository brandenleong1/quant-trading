import pandas as pd
import pytest

from quant.data.cash import annual_cash_rates

RATES = pd.DataFrame({
    'symbol': 'DGS3MO',
    'date': ['2024-01-02', '2024-01-03', '2024-01-04', '2024-01-05'],
    'value': [5.0, 5.2, float('nan'), 5.4],
})


def _rates_on(*days: str) -> list[float]:
    return annual_cash_rates(RATES, pd.DatetimeIndex(days)).tolist()


def test_each_day_uses_the_quote_from_before_it() -> None:
    """5 January's own quote isn't known when the day begins, and the 4th has none."""
    assert _rates_on('2024-01-03', '2024-01-04', '2024-01-05',
                     '2024-01-08') == pytest.approx([0.050, 0.052, 0.052, 0.054])


@pytest.mark.parametrize('day', ['2024-01-02', '2024-01-16'])
def test_no_quote_or_a_stale_one_is_an_error(day: str) -> None:
    with pytest.raises(ValueError, match = f'the week before {day}'):
        _rates_on(day)
