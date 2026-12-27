import pytest
from keyring.errors import NoKeyringError

from quant import credentials


def test_alpaca_paper_credentials_come_from_the_keyring(monkeypatch) -> None:
    stored = {
        ("alpaca-paper", "key-id"): "fake-id",
        ("alpaca-paper", "secret"): "fake-secret",
    }
    monkeypatch.setattr(credentials.keyring, "get_password", lambda service, name: stored.get((service, name)))
    keys = credentials.alpaca_paper_credentials()
    assert (keys.key_id, keys.secret_key) == ("fake-id", "fake-secret")
    assert "fake" not in repr(keys)


def test_a_missing_key_says_how_to_store_it(monkeypatch) -> None:
    monkeypatch.setattr(credentials.keyring, "get_password", lambda service, name: None)
    with pytest.raises(credentials.MissingCredential, match="service tiingo username api-key"):
        credentials.tiingo_api_key()


def test_no_keyring_says_what_to_start(monkeypatch) -> None:
    def no_keyring(service, name):
        raise NoKeyringError("No recommended backend was available.")

    monkeypatch.setattr(credentials.keyring, "get_password", no_keyring)
    with pytest.raises(credentials.MissingCredential, match="is a Secret Service"):
        credentials.tiingo_api_key()
