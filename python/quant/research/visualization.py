"""Line charts for reports, saved as PNG files."""

from collections.abc import Mapping
from pathlib import Path

import matplotlib
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, PercentFormatter

INK, QUIET_INK, GRID, BASELINE = '#191919', '#666666', '#e7e7e7', '#c2c2c2'

# One color per thing, the same in every chart. The order keeps neighbours apart for color-blind readers.
COLORS = {
    'SPY': '#257de0',
    'Equal weight': '#f47230',
    'QQQ': '#00b894',
    'IWM': '#f2a600',
    'TLT': '#ee7fac',
    'GLD': '#008a17',
}


def growth_chart(growth: pd.DataFrame, title: str, path: Path) -> None:
    """What $1 became, a line per column, on a log scale: the same height is the same percentage gain."""
    figure, axes = _line_chart(growth, title, {name: f'${growth[name].iloc[-1]:.2f}' for name in growth})
    axes.set_yscale('log', base = 2)
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f'${value:g}'))
    _save(figure, path)


def percent_chart(values: pd.DataFrame, title: str, path: Path) -> None:
    """Fractions as percentages, a line per column."""
    figure, axes = _line_chart(values, title, {name: '' for name in values})
    axes.yaxis.set_major_formatter(PercentFormatter(1.0, decimals = 0))
    _save(figure, path)


def correlation_chart(correlations: pd.DataFrame, title: str, path: Path) -> None:
    """Correlations from -1 to 1, a line per column."""
    figure, axes = _line_chart(
        correlations, title, {name: f'{correlations[name].iloc[-1]:.2f}'
                              for name in correlations}
    )
    axes.set_ylim(-1, 1)
    axes.axhline(0, color = BASELINE, linewidth = 1, zorder = 1)
    _save(figure, path)


def _line_chart(lines: pd.DataFrame, title: str, last_values: Mapping[str, str]):
    figure = Figure(figsize = (10, 5), layout = 'constrained', facecolor = 'white')
    axes = figure.add_subplot()
    for name in lines:
        label = f'{name}  {last_values[name]}'.strip()
        axes.plot(lines.index, lines[name], color = COLORS[name], linewidth = 1.5, label = label, zorder = 2)
    axes.set_title(title, loc = 'left', color = INK, fontsize = 13, pad = 32)
    axes.legend(
        loc = 'lower left',
        bbox_to_anchor = (0, 1.0),
        ncols = len(lines.columns),
        frameon = False,
        labelcolor = QUIET_INK
    )
    axes.grid(axis = 'y', color = GRID, linewidth = 0.8)
    axes.tick_params(colors = QUIET_INK, length = 0)
    axes.margins(x = 0.01)
    for side in ('top', 'left', 'right'):
        axes.spines[side].set_visible(False)
    axes.spines['bottom'].set_color(BASELINE)
    return figure, axes


def _save(figure: Figure, path: Path) -> None:
    with matplotlib.rc_context({'savefig.dpi': 150}):
        figure.savefig(path)
