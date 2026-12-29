import hashlib
import json
from datetime import UTC, datetime

import pandas as pd
import pyarrow as pa
import pytest

from quant.data import storage

RETRIEVED_AT = datetime(2026, 12, 27, 3, 15, tzinfo = UTC)


def _snapshot(**changes) -> storage.Snapshot:
    bars = pd.DataFrame({
        'symbol': ['SPY', 'SPY', 'QQQ'],
        'timestamp':
        pd.to_datetime(['2026-01-02 05:00', '2026-01-05 05:00', '2026-01-02 05:00'], utc = True),
        'close': [600.0, 602.5, 520.0],
    })
    fields = {
        'source': 'alpaca',
        'dataset': 'daily',
        'query': {
            'symbols': ['SPY', 'QQQ'],
            'feed': 'sip'
        },
        'tables': {
            'raw': bars,
            'all': bars.assign(close = bars['close'] * 0.99)
        },
        'time_column': 'timestamp',
    }
    return storage.Snapshot(**(fields | changes))


def test_write_snapshot_stores_each_table_and_a_manifest(tmp_path) -> None:
    directory = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)

    assert directory == tmp_path / 'alpaca' / 'daily' / '20261227T031500Z'
    assert sorted(path.name for path in directory.iterdir()) == ['all.parquet', 'manifest.json', 'raw.parquet']
    pd.testing.assert_frame_equal(pd.read_parquet(directory / 'raw.parquet'), _snapshot().tables['raw'])

    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['retrieved_at'] == '2026-12-27T03:15:00+00:00'
    assert manifest['query'] == {'symbols': ['SPY', 'QQQ'], 'feed': 'sip'}
    raw = manifest['tables']['raw']
    assert raw['rows'] == 3
    assert raw['sha256'] == hashlib.sha256((directory / 'raw.parquet').read_bytes()).hexdigest()
    assert raw['symbols']['SPY'] == {
        'rows': 2,
        'first': '2026-01-02 05:00:00+00:00',
        'last': '2026-01-05 05:00:00+00:00',
    }


def test_write_snapshot_never_overwrites_a_version(tmp_path) -> None:
    storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)
    with pytest.raises(FileExistsError, match = 'never overwritten'):
        storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)


def test_a_failed_write_leaves_no_version_behind(tmp_path) -> None:
    unwritable = pd.DataFrame({'symbol': ['SPY'], 'timestamp': [object()]})  # Parquet can't store a bare object
    with pytest.raises(pa.ArrowInvalid):
        storage.write_snapshot(_snapshot(tables = {'raw': unwritable}), tmp_path, RETRIEVED_AT)
    assert list((tmp_path / 'alpaca' / 'daily').iterdir()) == []


def test_snapshot_needs_the_symbol_and_time_columns() -> None:
    with pytest.raises(ValueError, match = r"needs the columns \['symbol'\]"):
        _snapshot(tables = {'raw': pd.DataFrame({'timestamp': []})})


def test_latest_snapshot_is_the_newest_version(tmp_path) -> None:
    storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)
    newer = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT.replace(day = 28))
    assert storage.latest_snapshot(tmp_path, 'alpaca', 'daily') == newer


def test_summarize_reads_a_table_back_through_duckdb(tmp_path) -> None:
    directory = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)
    summary = storage.summarize(directory / 'raw.parquet', 'timestamp')
    assert summary['symbol'].tolist() == ['QQQ', 'SPY']
    assert summary['rows'].tolist() == [1, 2]


def test_summarize_reports_times_in_utc_whatever_the_machines_zone(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv('TZ', 'America/Los_Angeles')
    directory = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)
    summary = storage.summarize(directory / 'raw.parquet', 'timestamp')
    assert str(summary.loc[summary['symbol'] == 'SPY', 'first'].iloc[0]) == '2026-01-02 05:00:00+00:00'


def test_find_snapshot_takes_a_version_or_latest(tmp_path) -> None:
    older = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT)
    newer = storage.write_snapshot(_snapshot(), tmp_path, RETRIEVED_AT.replace(day = 28))
    assert storage.find_snapshot(tmp_path, 'alpaca', 'daily', older.name) == older
    assert storage.find_snapshot(tmp_path, 'alpaca', 'daily', 'latest') == newer
    with pytest.raises(FileNotFoundError, match = '20200101T000000Z'):
        storage.find_snapshot(tmp_path, 'alpaca', 'daily', '20200101T000000Z')
