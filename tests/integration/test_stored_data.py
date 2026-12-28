"""The newest stored snapshots pass the data quality checks. Skipped where there's no data: in CI, and on WSL."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(not (ROOT / 'data' / 'raw' / 'tiingo').exists(), reason = 'no snapshots on this machine')
def test_every_flagged_row_is_explained() -> None:
    run = subprocess.run([sys.executable, ROOT / 'scripts' / 'check_data.py'], capture_output = True, text = True)
    assert run.returncode == 0, run.stdout + run.stderr
