from datetime import date
from pathlib import Path

import pytest

from quant.config import load_settings

VALID = """\
data_dir: data
universe: [SPY, QQQ]
download:
  alpaca:
    start: 2016-01-01
    feed: sip
  tiingo:
    start: 1993-01-01
"""


def _load(tmp_path: Path, text: str):
    path = tmp_path / 'settings.yaml'
    path.write_text(text)
    return load_settings(path, root = tmp_path)


def test_load_settings_reads_and_types_every_field(tmp_path) -> None:
    settings = _load(tmp_path, VALID)
    assert settings.data_dir == tmp_path / 'data'
    assert settings.raw_dir == tmp_path / 'data' / 'raw'
    assert settings.universe == ('SPY', 'QQQ')
    assert settings.alpaca.start == date(2016, 1, 1)
    assert settings.alpaca.feed == 'sip'
    assert settings.tiingo.start == date(1993, 1, 1)


@pytest.mark.parametrize(
    ('change', 'message'),
    [
        (('feed: sip', 'feed: nasdaq'), "download.alpaca.feed must be one of sip, iex, got 'nasdaq'"),
        (('[SPY, QQQ]', '[SPY, qqq]'), "upper-case tickers like SPY, got 'qqq'"),
        (('[SPY, QQQ]', '[SPY, SPY]'), 'lists a symbol twice'),
        (('[SPY, QQQ]', 'SPY'), "universe must be a list, got 'SPY'"),
        (('start: 2016-01-01', 'start: soon'), "download.alpaca.start must be a date, got 'soon'"),
        (('  tiingo:\n    start: 1993-01-01\n', ''), 'download.tiingo is missing'),
    ],
)
def test_load_settings_says_what_would_be_right(tmp_path, change: tuple[str, str], message: str) -> None:
    with pytest.raises(ValueError, match = 'settings.yaml: ') as error:
        _load(tmp_path, VALID.replace(*change))
    assert message in str(error.value)


def test_the_repositorys_development_settings_load() -> None:
    root = Path(__file__).resolve().parents[2]
    settings = load_settings(root / 'config' / 'development.yaml', root = root)
    assert settings.universe == ('SPY', 'QQQ', 'IWM', 'TLT', 'GLD')
