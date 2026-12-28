"""The data quality report: runs every check on a pair of snapshots, and matches what they flag to known explanations.

A flagged row isn't always wrong: crashes happen. Each one is looked into once, and the reason is written down in
`config/explained_rows.yaml`. A row without a reason there is unexplained, and the data isn't cleared for research until
none is left. A new download can only add unexplained rows, never hide them.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from quant.data.calendar import sessions
from quant.data.comparison import compare_sources, disagreements
from quant.data.quality import holder_returns, impossible_bars, session_problems, unexplained_jumps

SESSION_PROBLEM = 'session problem'
IMPOSSIBLE_BAR = 'impossible bar'
PRICE_JUMP = 'price jump'
SOURCE_GAP = 'source gap'
CHECKS = (SESSION_PROBLEM, IMPOSSIBLE_BAR, PRICE_JUMP, SOURCE_GAP)

Explanations = Mapping[tuple[str, str, date], str]  # (check, symbol, session) -> why the row is all right


@dataclass(frozen = True)
class QualityLimits:
    jump_threshold: float  # standard deviations of the previous returns
    jump_window_days: int
    max_close_gap_usd: float
    max_volume_gap: float  # fraction of the larger volume

    def __post_init__(self) -> None:
        if self.jump_threshold <= 0:
            raise ValueError(f'jump_threshold must be positive, got {self.jump_threshold}')
        if self.jump_window_days < 2:
            raise ValueError(f'jump_window_days must be at least 2, got {self.jump_window_days}')
        if self.max_close_gap_usd < 0:
            raise ValueError(f'max_close_gap_usd must not be negative, got {self.max_close_gap_usd}')
        if not 0 <= self.max_volume_gap <= 1:
            raise ValueError(f'max_volume_gap must be in [0, 1], got {self.max_volume_gap}')


def flagged_rows(tiingo: pd.DataFrame, alpaca: pd.DataFrame, through: date, limits: QualityLimits) -> pd.DataFrame:
    """Everything the checks flag: `check`, `symbol`, `session` (a date), and `detail`, what was seen.

    `tiingo` is its `prices` table, and `alpaca` its `raw` table. `through` is the last day asked for, so a table that
    stops before it is caught. Raises MergeError when a table has a day twice.
    """
    first_day = _sessions_of(tiingo).min().date()
    comparison = compare_sources(tiingo, alpaca)
    return pd.concat([
        _session_rows(session_problems(tiingo, sessions(first_day, through))),
        _impossible_rows(impossible_bars(tiingo)),
        _jump_rows(tiingo, unexplained_jumps(tiingo, limits.jump_threshold, limits.jump_window_days)),
        _one_source_rows(comparison[comparison['found_in'] != 'both']),
        _gap_rows(disagreements(comparison, limits.max_close_gap_usd, limits.max_volume_gap)),
    ],
                     ignore_index = True)


def with_explanations(flagged: pd.DataFrame, explanations: Explanations) -> pd.DataFrame:
    """`flagged` with an `explanation` column, empty where there's none."""
    keys = zip(flagged['check'], flagged['symbol'], flagged['session'], strict = True)
    return flagged.assign(explanation = [explanations.get(key, '') for key in keys])


def load_explanations(path: Path) -> Explanations:
    """Reads the explanations file. Raises ValueError for an unknown check, an empty reason, or a row given twice."""
    explanations = {}
    for check, entries in (yaml.safe_load(path.read_text()) or {}).items():
        if check not in CHECKS:
            raise ValueError(f"{path}: checks are {', '.join(CHECKS)}, got {check!r}")
        for entry in entries:
            why = str(entry.get('why') or '').strip()
            if not why:
                raise ValueError(f'{path}: {check}, {entry}: why must say why the row is all right')
            for session in entry['sessions']:
                if type(session) is not date:
                    raise ValueError(f'{path}: {check}, {entry["symbol"]}: sessions are dates, got {session!r}')
                key = (check, entry['symbol'], session)
                if key in explanations:
                    raise ValueError(f'{path}: {check}, {entry["symbol"]}, {session} is explained twice')
                explanations[key] = why
    return explanations


def render_markdown(rows: pd.DataFrame, snapshots: Mapping[str, str], limits: QualityLimits) -> str:
    """The report. `rows` comes from `with_explanations`; `snapshots` maps a source to the version checked."""
    unexplained = rows[rows['explanation'] == '']
    counts = [
        f"| {check} | {(rows['check'] == check).sum()} | {(unexplained['check'] == check).sum()} |" for check in CHECKS
    ]
    return '\n'.join([
        '# Data Quality Report',
        '',
        *[f'- **{source}:** snapshot `{version}`' for source, version in snapshots.items()],
        f'- **Price jump:** over {limits.jump_threshold:g} standard deviations of the previous '
        f'{limits.jump_window_days} returns',
        f'- **Source gap:** closes over ${limits.max_close_gap_usd:.2f} apart, volumes over '
        f'{limits.max_volume_gap:.0%} apart, or a day only one source has',
        '',
        f'**Result:** {len(rows)} flagged, {len(unexplained)} unexplained.',
        '',
        '| Check | Flagged | Unexplained |',
        '|---|---|---|',
        *counts,
        '',
        '## Unexplained',
        '',
        *_markdown_table(unexplained),
        '',
        '## Explained',
        '',
        *_markdown_table(rows[rows['explanation'] != '']),
        '',
    ])


def _markdown_table(rows: pd.DataFrame) -> list[str]:
    if rows.empty:
        return ['None.']
    columns = ['check', 'symbol', 'session', 'detail', 'explanation']
    lines = ['| Check | Symbol | Session | Seen | Explanation |', '|---|---|---|---|---|']
    return lines + [
        '| ' + ' | '.join(str(value) for value in row) + ' |' for row in rows[columns].itertuples(index = False)
    ]


def _session_rows(problems: pd.DataFrame) -> pd.DataFrame:
    return _rows(SESSION_PROBLEM, problems['symbol'], problems['session'], problems['problem'].astype(str))


def _impossible_rows(bars: pd.DataFrame) -> pd.DataFrame:
    detail = [
        f'open {bar.open}, high {bar.high}, low {bar.low}, close {bar.close}, volume {bar.volume}'
        for bar in bars.itertuples()
    ]
    return _rows(IMPOSSIBLE_BAR, bars['symbol'], _sessions_of(bars), detail)


def _jump_rows(tiingo: pd.DataFrame, jumps: pd.DataFrame) -> pd.DataFrame:
    returns = holder_returns(tiingo).loc[jumps.index]
    return _rows(PRICE_JUMP, jumps['symbol'], _sessions_of(jumps), [f'return {value:+.1%}' for value in returns])


def _one_source_rows(rows: pd.DataFrame) -> pd.DataFrame:
    return _rows(SOURCE_GAP, rows['symbol'], rows['session'], [f'only in {source}' for source in rows['found_in']])


def _gap_rows(gaps: pd.DataFrame) -> pd.DataFrame:
    detail = [
        f'close ${row.close_tiingo:.2f} and ${row.close_alpaca:.2f}, '
        f'volume {row.volume_tiingo:,.0f} and {row.volume_alpaca:,.0f} (Tiingo and Alpaca)' for row in gaps.itertuples()
    ]
    return _rows(SOURCE_GAP, gaps['symbol'], gaps['session'], detail)


def _rows(check: str, symbols: pd.Series, days: pd.Series, detail) -> pd.DataFrame:
    return pd.DataFrame({
        'check': check,
        'symbol': symbols.tolist(),
        'session': [day.date() for day in days],
        'detail': list(detail),
    })


def _sessions_of(tiingo: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(tiingo['date'].str[:10])
