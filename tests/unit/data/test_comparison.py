import pandas as pd
import pytest

from quant.data.comparison import compare_sources, disagreements


def _tiingo(symbol: str, closes: dict[str, float], volume: int = 1000) -> pd.DataFrame:
    """Tiingo's table for one symbol; `closes` maps a day to its close."""
    days = [f'{day}T00:00:00.000Z' for day in closes]
    return pd.DataFrame({'symbol': symbol, 'date': days, 'close': list(closes.values()), 'volume': volume})


def _alpaca(symbol: str, closes: dict[str, float], volume: float = 1000.0) -> pd.DataFrame:
    """Alpaca's table for one symbol: each day is stamped at midnight in New York, in UTC."""
    stamps = pd.DatetimeIndex(list(closes)).tz_localize('America/New_York').tz_convert('UTC')
    return pd.DataFrame({'symbol': symbol, 'timestamp': stamps, 'close': list(closes.values()), 'volume': volume})


def _days(comparison: pd.DataFrame) -> list[str]:
    return comparison['session'].dt.strftime('%Y-%m-%d').tolist()


# --- compare_sources ---


def test_the_same_session_lines_up_in_winter_and_summer() -> None:
    closes = {'2024-01-02': 100.0, '2024-07-01': 110.0}
    comparison = compare_sources(_tiingo('SPY', closes), _alpaca('SPY', closes))
    assert _days(comparison) == ['2024-01-02', '2024-07-01']
    assert comparison['found_in'].tolist() == ['both', 'both']
    assert comparison['close_tiingo'].tolist() == comparison['close_alpaca'].tolist() == [100.0, 110.0]
    assert comparison['session'].dt.tz is None


def test_a_session_only_one_source_has_is_kept_and_labelled() -> None:
    tiingo = _tiingo('SPY', {'2024-01-02': 1.0, '2024-01-03': 2.0, '2024-01-05': 4.0})
    alpaca = _alpaca('SPY', {'2024-01-02': 1.0, '2024-01-04': 3.0, '2024-01-05': 4.0})
    comparison = compare_sources(tiingo, alpaca)
    assert _days(comparison) == ['2024-01-02', '2024-01-03', '2024-01-04', '2024-01-05']
    assert comparison['found_in'].tolist() == ['both', 'tiingo', 'alpaca', 'both']
    assert comparison['close_alpaca'].isna().tolist() == [False, True, False, False]


def test_only_the_period_both_cover_is_compared() -> None:
    tiingo = _tiingo('SPY', {'1993-01-29': 1.0, '2024-01-02': 2.0, '2024-01-03': 3.0})
    alpaca = _alpaca('SPY', {'2024-01-02': 2.0, '2024-01-03': 3.0, '2024-01-04': 4.0})
    assert _days(compare_sources(tiingo, alpaca)) == ['2024-01-02', '2024-01-03']


def test_symbols_are_not_mixed_up() -> None:
    days = ['2024-01-02', '2024-01-03']
    tiingo = pd.concat([_tiingo('SPY', dict.fromkeys(days, 600.0)), _tiingo('GLD', dict.fromkeys(days, 44.0))])
    alpaca = pd.concat([_alpaca('GLD', dict.fromkeys(days, 44.0)), _alpaca('SPY', dict.fromkeys(days, 600.0))])
    comparison = compare_sources(tiingo, alpaca)
    assert comparison['symbol'].tolist() == ['GLD', 'GLD', 'SPY', 'SPY']
    assert _days(comparison) == days * 2
    assert comparison['close_tiingo'].tolist() == comparison['close_alpaca'].tolist() == [44.0, 44.0, 600.0, 600.0]


@pytest.mark.parametrize('duplicated', ['tiingo', 'alpaca'])
def test_a_day_a_source_has_twice_is_an_error(duplicated: str) -> None:
    """A join would otherwise pair up every combination, and quietly add rows."""
    sources = {'tiingo': _tiingo('SPY', {'2024-01-02': 1.0}), 'alpaca': _alpaca('SPY', {'2024-01-02': 1.0})}
    sources[duplicated] = pd.concat([sources[duplicated]] * 2)
    with pytest.raises(pd.errors.MergeError):
        compare_sources(sources['tiingo'], sources['alpaca'])


def test_the_sources_are_not_changed() -> None:
    tiingo, alpaca = _tiingo('SPY', {'2024-01-02': 1.0}), _alpaca('SPY', {'2024-01-02': 1.0})
    originals = tiingo.copy(), alpaca.copy()
    compare_sources(tiingo, alpaca)
    pd.testing.assert_frame_equal(tiingo, originals[0])
    pd.testing.assert_frame_equal(alpaca, originals[1])


# --- disagreements ---


def _comparison(
    close_tiingo = 100.0, close_alpaca = 100.0, volume_tiingo = 1000.0, volume_alpaca = 1000.0, found_in = 'both'
):
    return pd.DataFrame({
        'symbol': ['SPY'],
        'session': pd.to_datetime(['2024-01-02']),
        'close_tiingo': [close_tiingo],
        'close_alpaca': [close_alpaca],
        'volume_tiingo': [volume_tiingo],
        'volume_alpaca': [volume_alpaca],
        'found_in': [found_in],
    })


@pytest.mark.parametrize(
    ('change', 'is_flagged'),
    [
        ({}, False),
        ({
            'close_alpaca': 100.05
        }, True),
        ({
            'close_alpaca': 99.95
        }, True),
        ({
            'close_alpaca': 100.01
        }, False),  # exactly the maximum, though 100.01 - 100.00 > 0.01 in floating point
        ({
            'volume_alpaca': 1200.0
        }, True),
        ({
            'volume_alpaca': 800.0
        }, True),
        ({
            'volume_alpaca': 950.0
        }, False),
        ({
            'close_alpaca': float('nan'),
            'volume_alpaca': float('nan'),
            'found_in': 'tiingo'
        }, False),
    ],
)
def test_disagreements_flags_gaps_over_the_maximum(change: dict, is_flagged: bool) -> None:
    flagged = disagreements(_comparison(**change), max_close_gap_usd = 0.01, max_volume_gap = 0.10)
    assert len(flagged) == int(is_flagged)


def test_the_volume_gap_is_a_fraction_not_a_count() -> None:
    """Fifty thousand shares apart is nothing on eighty million."""
    busy = _comparison(volume_tiingo = 80_000_000, volume_alpaca = 80_050_000)
    assert disagreements(busy, max_close_gap_usd = 0.01, max_volume_gap = 0.10).empty
