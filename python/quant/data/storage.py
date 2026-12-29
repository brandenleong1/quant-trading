"""Raw snapshots: what a provider returned, written once and never changed.

Each download writes a new snapshot directory, `<raw_dir>/<source>/<dataset>/<version>/`, holding one Parquet file per
table and a `manifest.json` (what was asked for, when, and each table's rows, dates, and SHA-256). The version is the
retrieval time in UTC, e.g. `20261227T031500Z`, so versions sort in time order. A snapshot is written to a hidden
staging directory and renamed into place, so a failed download leaves no partial version. Corrections never edit a
snapshot: they make a processed version elsewhere.
"""

import hashlib
import json
import re
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

MANIFEST = 'manifest.json'
VERSION_FORMAT = '%Y%m%dT%H%M%SZ'
_COLUMN_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


@dataclass(frozen = True)
class Snapshot:
    """One download, ready to store.

    `tables` maps a table name (`raw`, `all`, `prices`) to the provider's rows, each with a `symbol` column and the
    provider's time column, `time_column`. `query` is what was asked for, as sent.
    """

    source: str
    dataset: str
    query: Mapping[str, object]
    tables: Mapping[str, pd.DataFrame]
    time_column: str

    def __post_init__(self) -> None:
        if not _COLUMN_NAME.match(self.time_column):
            raise ValueError(f'time_column must be a plain column name, got {self.time_column!r}')
        for name, table in self.tables.items():
            absent = {'symbol', self.time_column} - set(table.columns)
            if absent:
                raise ValueError(f'table {name!r} needs the columns {sorted(absent)}')


def write_snapshot(snapshot: Snapshot, raw_dir: Path, retrieved_at: datetime) -> Path:
    """Writes `snapshot` as a new version under `raw_dir` and returns its directory. Never overwrites a version."""
    version = retrieved_at.astimezone(UTC).strftime(VERSION_FORMAT)
    target = raw_dir / snapshot.source / snapshot.dataset / version
    if target.exists():
        raise FileExistsError(f'{target} already exists, and raw snapshots are never overwritten')
    staging = target.with_name(f'.{version}.partial')
    staging.mkdir(parents = True)
    try:
        _write_tables_and_manifest(snapshot, staging, retrieved_at)
    except BaseException:
        shutil.rmtree(staging, ignore_errors = True)
        raise
    staging.rename(target)
    return target


def latest_snapshot(raw_dir: Path, source: str, dataset: str) -> Path:
    """The newest snapshot directory of `source`'s `dataset`."""
    parent = raw_dir / source / dataset
    versions = sorted(path for path in parent.glob('*') if path.is_dir() and not path.name.startswith('.'))
    if not versions:
        raise FileNotFoundError(f'no snapshots under {parent}; run scripts/download_data.py first')
    return versions[-1]


def find_snapshot(raw_dir: Path, source: str, dataset: str, version: str) -> Path:
    """The snapshot directory of one version of `source`'s `dataset`, or of the newest when `version` is 'latest'."""
    if version == 'latest':
        return latest_snapshot(raw_dir, source, dataset)
    directory = raw_dir / source / dataset / version
    if not directory.is_dir():
        raise FileNotFoundError(f'no snapshot {directory}')
    return directory


def summarize(table_path: Path, time_column: str) -> pd.DataFrame:
    """Rows, and the first and last times, per symbol of a stored table, read back through DuckDB."""
    if not _COLUMN_NAME.match(time_column):
        raise ValueError(f'time_column must be a plain column name, got {time_column!r}')
    query = (
        f'SELECT symbol, count(*) AS rows, min("{time_column}") AS first, max("{time_column}") AS last '
        'FROM read_parquet(?) GROUP BY symbol ORDER BY symbol'
    )
    with duckdb.connect() as connection:
        connection.execute("SET TimeZone = 'UTC'")  # DuckDB shows times in the machine's zone otherwise
        return connection.execute(query, [str(table_path)]).df()


def _write_tables_and_manifest(snapshot: Snapshot, directory: Path, retrieved_at: datetime) -> None:
    tables = {}
    for name, table in snapshot.tables.items():
        path = directory / f'{name}.parquet'
        table.to_parquet(path, index = False)
        tables[name] = _table_record(table, snapshot.time_column, path)
    manifest = {
        'source': snapshot.source,
        'dataset': snapshot.dataset,
        'retrieved_at': retrieved_at.astimezone(UTC).isoformat(),
        'query': dict(snapshot.query),
        'time_column': snapshot.time_column,
        'tables': tables,
    }
    (directory / MANIFEST).write_text(json.dumps(manifest, indent = 2) + '\n')


def _table_record(table: pd.DataFrame, time_column: str, path: Path) -> dict:
    by_symbol = table.groupby('symbol')[time_column].agg(['count', 'min', 'max'])
    return {
        'file': path.name,
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'rows': len(table),
        'symbols': {
            str(symbol): {
                'rows': int(count),
                'first': str(first),
                'last': str(last)
            }
            for symbol, count, first, last in by_symbol.itertuples(name = None)
        },
    }
