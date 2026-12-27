import importlib

import pytest

SUBPACKAGES = ["data", "research", "strategies", "risk", "backtest", "execution", "monitoring"]


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_subpackage_imports(name: str) -> None:
    module = importlib.import_module(f"quant.{name}")
    assert module.__doc__, f"quant.{name} needs a docstring saying what it's for"
