"""Settings for research runs, read once from a YAML file in `config/` by an entry point, and checked as they're read.

Relative paths in the file are relative to `root`, the repository's root, which the entry point passes in.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from quant.data.quality_report import QualityLimits

FEEDS = ('sip', 'iex')
_SYMBOL = re.compile(r'^[A-Z][A-Z.]{0,9}$')


@dataclass(frozen = True)
class AlpacaSettings:
    start: date
    feed: str  # "sip": every exchange; "iex": one exchange's share of the volume

    def __post_init__(self) -> None:
        if self.feed not in FEEDS:
            raise ValueError(f"download.alpaca.feed must be one of {', '.join(FEEDS)}, got {self.feed!r}")


@dataclass(frozen = True)
class TiingoSettings:
    start: date


@dataclass(frozen = True)
class FredSettings:
    series: str
    start: date


@dataclass(frozen = True)
class Settings:
    data_dir: Path
    universe: tuple[str, ...]
    alpaca: AlpacaSettings
    tiingo: TiingoSettings
    fred: FredSettings
    quality: QualityLimits

    def __post_init__(self) -> None:
        if not self.universe:
            raise ValueError('universe must list at least one symbol')
        for symbol in self.universe:
            if not _SYMBOL.match(symbol):
                raise ValueError(f'universe symbols are upper-case tickers like SPY, got {symbol!r}')
        if len(set(self.universe)) != len(self.universe):
            raise ValueError(f'universe lists a symbol twice: {list(self.universe)}')

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / 'raw'


def load_settings(path: Path, root: Path) -> Settings:
    """Reads and checks a settings file. Raises ValueError naming the file and what would be right."""
    document = yaml.safe_load(path.read_text()) or {}
    try:
        return _parse(document, root)
    except ValueError as error:
        raise ValueError(f'{path}: {error}') from error


def _parse(document: dict, root: Path) -> Settings:
    download = _value(document, 'download', dict)
    alpaca = _value(download, 'alpaca', dict, at = 'download.')
    tiingo = _value(download, 'tiingo', dict, at = 'download.')
    fred = _value(download, 'fred', dict, at = 'download.')
    quality = _value(document, 'quality', dict)
    return Settings(
        data_dir = root / _value(document, 'data_dir', str),
        universe = tuple(_value(document, 'universe', list)),
        alpaca = AlpacaSettings(
            start = _value(alpaca, 'start', date, at = 'download.alpaca.'),
            feed = _value(alpaca, 'feed', str, at = 'download.alpaca.'),
        ),
        tiingo = TiingoSettings(start = _value(tiingo, 'start', date, at = 'download.tiingo.')),
        fred = FredSettings(
            series = _value(fred, 'series', str, at = 'download.fred.'),
            start = _value(fred, 'start', date, at = 'download.fred.'),
        ),
        quality = QualityLimits(
            jump_threshold = _value(quality, 'jump_threshold', float, at = 'quality.'),
            jump_window_days = _value(quality, 'jump_window_days', int, at = 'quality.'),
            max_close_gap_usd = _value(quality, 'max_close_gap_usd', float, at = 'quality.'),
            max_volume_gap = _value(quality, 'max_volume_gap', float, at = 'quality.'),
        ),
    )


def _value(section: dict, key: str, kind: type, at: str = ''):
    if key not in section:
        raise ValueError(f'{at}{key} is missing')
    value = section[key]
    if not isinstance(value, kind):
        raise ValueError(f'{at}{key} must be a {kind.__name__}, got {value!r}')
    return value
