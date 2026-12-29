"""Downloads daily prices and the cash rate into new raw snapshots, then reads each back through DuckDB.

    python scripts/download_data.py                     # every source, with config/development.yaml
    python scripts/download_data.py --source alpaca     # one source

Alpaca and Tiingo need their keys in the OS keyring (python/quant/credentials.py says which); FRED needs none. Asks only
for days that have ended in New York. Each run adds a snapshot under data/raw/<source>/daily/; none is ever overwritten.
"""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import requests

from quant import config, credentials
from quant.data import storage
from quant.data.daily import DailyRequest, last_full_day
from quant.data.providers import alpaca, fred, tiingo

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('alpaca', 'tiingo', 'fred')


def main() -> None:
    args = _parse_args()
    try:
        settings = config.load_settings(args.config, root = REPO_ROOT)
        for source in args.source or SOURCES:
            retrieved_at = datetime.now(UTC)
            snapshot = _download(source, settings, last_full_day(retrieved_at))
            directory = storage.write_snapshot(snapshot, settings.raw_dir, retrieved_at)
            _print_summary(directory, snapshot)
    except (credentials.MissingCredential, ValueError) as error:
        sys.exit(f'error: {error}')


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description = __doc__, formatter_class = argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type = Path, default = REPO_ROOT / 'config' / 'development.yaml')
    parser.add_argument(
        '--source', choices = SOURCES, action = 'append', help = 'download only this source (repeatable)'
    )
    return parser.parse_args()


def _download(source: str, settings: config.Settings, through) -> storage.Snapshot:
    if source == 'alpaca':
        keys = credentials.alpaca_paper_credentials()
        request = DailyRequest(settings.universe, settings.alpaca.start, through)
        return alpaca.daily_bars(alpaca.connect(keys.key_id, keys.secret_key), request, settings.alpaca.feed)
    if source == 'fred':
        return fred.daily_rates(
            requests.Session(), DailyRequest((settings.fred.series, ), settings.fred.start, through)
        )
    request = DailyRequest(settings.universe, settings.tiingo.start, through)
    return tiingo.daily_prices(tiingo.connect(credentials.tiingo_api_key()), request)


def _print_summary(directory: Path, snapshot: storage.Snapshot) -> None:
    print(f'\n{directory.relative_to(REPO_ROOT)}')
    for name in snapshot.tables:
        print(f'  {name}:')
        summary = storage.summarize(directory / f'{name}.parquet', snapshot.time_column)
        print('    ' + summary.to_string(index = False).replace('\n', '\n    '))


if __name__ == '__main__':
    main()
