"""Checks the newest Tiingo and Alpaca snapshots, and writes a report to reports/data_quality/.

    python scripts/check_data.py

Exits with 1 when a flagged row has no explanation in config/explained_rows.yaml. Reads only stored snapshots: it needs
no keys and no network.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from quant import config
from quant.data import quality_report, storage

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    args = _parse_args()
    try:
        settings = config.load_settings(args.config, root = REPO_ROOT)
        explanations = quality_report.load_explanations(args.explanations)
        tiingo_dir = storage.latest_snapshot(settings.raw_dir, 'tiingo', 'daily')
        alpaca_dir = storage.latest_snapshot(settings.raw_dir, 'alpaca', 'daily')
        flagged = quality_report.flagged_rows(
            tiingo = pd.read_parquet(tiingo_dir / 'prices.parquet'),
            alpaca = pd.read_parquet(alpaca_dir / 'raw.parquet'),
            through = _last_day_asked_for(tiingo_dir),
            limits = settings.quality,
        )
    except (FileNotFoundError, ValueError) as error:  # a table with a day twice is a MergeError, a ValueError
        sys.exit(f'error: {error}')

    rows = quality_report.with_explanations(flagged, explanations)
    snapshots = {'Tiingo': tiingo_dir.name, 'Alpaca': alpaca_dir.name}
    path = REPO_ROOT / 'reports' / 'data_quality' / f'{tiingo_dir.name}.md'
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_text(quality_report.render_markdown(rows, snapshots, settings.quality))

    unexplained = rows[rows['explanation'] == '']
    print(f'{len(rows)} flagged, {len(unexplained)} unexplained: {path.relative_to(REPO_ROOT)}')
    if not unexplained.empty:
        print(unexplained[['check', 'symbol', 'session', 'detail']].to_string(index = False))
        sys.exit(1)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description = __doc__, formatter_class = argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type = Path, default = REPO_ROOT / 'config' / 'development.yaml')
    parser.add_argument('--explanations', type = Path, default = REPO_ROOT / 'config' / 'explained_rows.yaml')
    return parser.parse_args()


def _last_day_asked_for(tiingo_dir: Path) -> date:
    manifest = json.loads((tiingo_dir / storage.MANIFEST).read_text())
    return date.fromisoformat(manifest['query']['endDate'])


if __name__ == '__main__':
    main()
