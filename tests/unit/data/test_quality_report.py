from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from quant.data.calendar import sessions
from quant.data.quality_report import (
    CHECKS,
    QualityLimits,
    flagged_rows,
    load_explanations,
    render_markdown,
    with_explanations,
)

LIMITS = QualityLimits(jump_threshold = 6.0, jump_window_days = 20, max_close_gap_usd = 0.50, max_volume_gap = 0.30)
DAYS = sessions(date(2024, 1, 2), date(2024, 3, 28))


def _sources(days: pd.DatetimeIndex = DAYS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A clean SPY in both sources, wobbling by 1% a day."""
    close = [100.0 if row % 2 == 0 else 101.0 for row in range(len(days))]
    bars = pd.DataFrame({'symbol': 'SPY', 'open': close, 'high': 102.0, 'low': 99.0, 'close': close, 'volume': 1000.0})
    tiingo = bars.assign(date = days.strftime('%Y-%m-%dT00:00:00.000Z'), splitFactor = 1.0, divCash = 0.0)
    alpaca = bars.assign(timestamp = days.tz_localize('America/New_York').tz_convert('UTC'))
    return tiingo, alpaca


def _flagged(tiingo: pd.DataFrame, alpaca: pd.DataFrame) -> list[tuple]:
    rows = flagged_rows(tiingo, alpaca, through = date(2024, 3, 28), limits = LIMITS)
    return list(rows[['check', 'symbol', 'session']].itertuples(index = False, name = None))


def test_clean_data_has_nothing_flagged() -> None:
    assert _flagged(*_sources()) == []


def test_each_check_reaches_the_report() -> None:
    tiingo, alpaca = _sources()
    tiingo.loc[10, 'high'] = 1.0
    tiingo.loc[30, ['close', 'high']] = 150.0  # in both sources, so only a jump
    alpaca.loc[30, 'close'] = 150.0
    alpaca.loc[5, 'volume'] = 100.0
    tiingo, alpaca = tiingo.drop(index = 50).reset_index(drop = True), alpaca.drop(index = 3)
    flagged = _flagged(tiingo, alpaca)
    assert ('session problem', 'SPY', DAYS[50].date()) in flagged
    assert ('impossible bar', 'SPY', DAYS[10].date()) in flagged
    assert ('price jump', 'SPY', DAYS[30].date()) in flagged
    assert ('source gap', 'SPY', DAYS[5].date()) in flagged
    assert ('source gap', 'SPY', DAYS[3].date()) in flagged  # a day only Tiingo has
    assert ('source gap', 'SPY', DAYS[50].date()) in flagged  # a day only Alpaca has


def test_data_that_stops_early_is_flagged() -> None:
    assert _flagged(*_sources(DAYS[:-1])) == [('session problem', 'SPY', date(2024, 3, 28))]


def test_an_explanation_covers_only_its_own_row() -> None:
    flagged = pd.DataFrame({
        'check': ['price jump', 'source gap', 'price jump'],
        'symbol': ['SPY', 'SPY', 'QQQ'],
        'session': [date(2020, 3, 9)] * 3,
        'detail': 'seen',
    })
    rows = with_explanations(flagged, {('price jump', 'SPY', date(2020, 3, 9)): 'COVID'})
    assert rows['explanation'].tolist() == ['COVID', '', '']
    report = render_markdown(rows, {'Tiingo': 'v1'}, LIMITS)
    assert '3 flagged, 2 unexplained' in report
    assert '| price jump | 2 | 1 |' in report


@pytest.mark.parametrize(
    ('text', 'message'),
    [
        ('price jmp: [{symbol: SPY, sessions: [2020-03-09], why: COVID}]', "got 'price jmp'"),
        ('price jump: [{symbol: SPY, sessions: [2020-03-09], why: ""}]', 'why must say'),
        ('price jump: [{symbol: SPY, sessions: [2020-03-09, 2020-03-09], why: COVID}]', 'explained twice'),
        ('price jump: [{symbol: SPY, sessions: [March], why: COVID}]', 'sessions are dates'),
    ],
)
def test_load_explanations_says_what_is_wrong(tmp_path, text: str, message: str) -> None:
    path = tmp_path / 'explained.yaml'
    path.write_text(text)
    with pytest.raises(ValueError, match = message):
        load_explanations(path)


def test_the_repositorys_explanations_load() -> None:
    root = Path(__file__).resolve().parents[3]
    explanations = load_explanations(root / 'config' / 'explained_rows.yaml')
    assert {check for check, _, _ in explanations} <= set(CHECKS)
    assert sum(check == 'price jump' for check, _, _ in explanations) == 15
    assert sum(check == 'source gap' for check, _, _ in explanations) == 20
