"""Runs experiment 001, the market baselines, and writes its report, charts, and manifest to reports/001/.

    python scripts/run_baselines.py

Reads only stored snapshots: it needs no keys and no network.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

from quant import config
from quant.backtest.baselines import EQUAL_WEIGHT, equal_weight_returns, measures, returns_by_fund
from quant.backtest.performance import drawdowns
from quant.data import storage
from quant.data.cash import annual_cash_rates
from quant.research import visualization

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = REPO_ROOT / 'experiments' / '001_market_baselines' / 'config.yaml'


def main() -> None:
    args = _parse_args()
    experiment = yaml.safe_load(args.experiment.read_text())
    try:
        raw_dir = config.load_settings(args.config, root = REPO_ROOT).raw_dir
        snapshots = {
            source: storage.find_snapshot(raw_dir, source, 'daily', version)
            for source, version in experiment['snapshots'].items()
        }
    except (FileNotFoundError, ValueError) as error:
        sys.exit(f'error: {error}')
    out = REPO_ROOT / 'reports' / '001'
    out.mkdir(parents = True, exist_ok = True)

    prices = pd.read_parquet(snapshots['tiingo'] / 'prices.parquet')
    every_return = returns_by_fund(prices)[experiment['funds']]
    cash_rates = annual_cash_rates(pd.read_parquet(snapshots['fred'] / 'rates.parquet'), every_return.index[1:])
    shared = every_return[every_return.index > pd.Timestamp(experiment['start'])]
    baselines = pd.DataFrame({'SPY': shared['SPY'], EQUAL_WEIGHT: equal_weight_returns(shared)})

    results = {
        'shared_period': {
            name: measures(returns, cash_rates)
            for name, returns in {
                **baselines,
                **shared.drop(columns = 'SPY')
            }.items()
        },
        'full_history': {
            'SPY': measures(every_return['SPY'].dropna(), cash_rates)
        },
    }
    correlations = shared.corr()
    _draw_charts(baselines, shared, experiment['correlation_window_days'], out)
    versions = {source: directory.name for source, directory in snapshots.items()}
    (out / 'report.md').write_text(_report(results, correlations, versions, experiment['correlation_window_days']))
    manifest = {'experiment': experiment, 'snapshots': versions, 'code': _code_version(), 'results': results}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent = 2, default = str) + '\n')
    print((out / 'report.md').read_text())


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description = __doc__, formatter_class = argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type = Path, default = REPO_ROOT / 'config' / 'development.yaml')
    parser.add_argument('--experiment', type = Path, default = EXPERIMENT)
    return parser.parse_args()


def _draw_charts(baselines: pd.DataFrame, shared: pd.DataFrame, window_days: int, out: Path) -> None:
    visualization.growth_chart((1 + baselines).cumprod(), 'What $1 became (log scale)', out / 'growth.png')
    visualization.percent_chart(
        baselines.apply(drawdowns), 'Drawdown from the highest value so far', out / 'drawdown.png'
    )
    with_spy = shared.drop(columns = 'SPY').rolling(window_days).corr(shared['SPY']).dropna()
    title = f'Correlation with SPY over the previous {window_days} sessions'
    visualization.correlation_chart(with_spy, title, out / 'correlation.png')


def _report(results: dict, correlations: pd.DataFrame, versions: dict[str, str], window_days: int) -> str:
    return '\n'.join([
        '# Experiment 001: Market Baselines',
        '',
        *[f'- **{source}:** snapshot `{version}`' for source, version in versions.items()],
        '- Before trading costs, with dividends. Sharpe ratios use the average 3-month Treasury yield of the period.',
        '',
        '## The Period All Five Funds Share',
        '',
        *_measures_table(results['shared_period']),
        '',
        '![What $1 became](growth.png)',
        '',
        '![Drawdown](drawdown.png)',
        '',
        "## SPY's Full History",
        '',
        *_measures_table(results['full_history']),
        '',
        '## Correlations of Daily Returns',
        '',
        '| | ' + ' | '.join(correlations.columns) + ' |',
        '|---' * (len(correlations.columns) + 1) + '|',
        *[f'| {name} | ' + ' | '.join(f'{value:.2f}' for value in row) + ' |' for name, row in correlations.iterrows()],
        '',
        f'![Correlation with SPY over {window_days} sessions](correlation.png)',
        '',
    ])


def _measures_table(rows: dict[str, dict]) -> list[str]:
    first = next(iter(rows.values()))
    lines = [
        f"Returns from {first['first_return']} to {first['last_return']}.",
        '',
        '| | Total | Annual | Volatility | Sharpe | Worst drawdown | On |',
        '|---|---|---|---|---|---|---|',
    ]
    for name, row in rows.items():
        lines.append(
            f"| {name} | {row['total_return']:.0%} | {row['annual_return']:.1%} | {row['annual_volatility']:.1%} "
            f"| {row['sharpe_ratio']:.2f} | {row['worst_drawdown']:.1%} | {row['worst_drawdown_day']} |"
        )
    return lines


def _code_version() -> dict[str, str | bool]:
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd = REPO_ROOT, capture_output = True, text = True)
    changes = subprocess.run(['git', 'status', '--porcelain'], cwd = REPO_ROOT, capture_output = True, text = True)
    return {'commit': commit.stdout.strip(), 'has_uncommitted_changes': bool(changes.stdout.strip())}


if __name__ == '__main__':
    main()
