import pytest
from secretstorage.exceptions import SecretServiceNotAvailableException

from quant import credentials


class FakeEntry:

    def __init__(self, secret: str, locked: bool = False) -> None:
        self.secret = secret
        self.locked = locked

    def is_locked(self) -> bool:
        return self.locked

    def unlock(self) -> bool:
        self.locked = False
        return False

    def get_secret(self) -> bytes:
        assert not self.locked, 'read before unlocking'
        return self.secret.encode()


class FakeConnection:

    def close(self) -> None:
        pass


@pytest.fixture
def stored(monkeypatch) -> dict[tuple[str, str], FakeEntry]:
    """The keyring's entries by (service, name); a test adds what it needs."""
    entries = {}

    def search_items(connection, attributes):
        assert set(attributes) == {'service', 'name'}
        entry = entries.get((attributes['service'], attributes['name']))
        return iter([entry] if entry else [])

    monkeypatch.setattr(credentials.secretstorage, 'dbus_init', FakeConnection)
    monkeypatch.setattr(credentials.secretstorage, 'search_items', search_items)
    return entries


def test_alpaca_paper_credentials_come_from_the_keyring(stored) -> None:
    stored['alpaca-paper', 'key-id'] = FakeEntry('fake-id')
    stored['alpaca-paper', 'secret'] = FakeEntry('fake-secret')
    keys = credentials.alpaca_paper_credentials()
    assert (keys.key_id, keys.secret_key) == ('fake-id', 'fake-secret')
    assert 'fake' not in repr(keys)


def test_a_locked_entry_is_unlocked_first(stored) -> None:
    stored['tiingo', 'api-key'] = FakeEntry('fake-key', locked = True)
    assert credentials.tiingo_api_key() == 'fake-key'


def test_a_missing_key_says_how_to_store_it(stored) -> None:
    with pytest.raises(credentials.MissingCredential, match = 'service tiingo name api-key'):
        credentials.tiingo_api_key()


def test_no_keyring_says_what_to_start(monkeypatch) -> None:

    def no_service():
        raise SecretServiceNotAvailableException('no D-Bus session')

    monkeypatch.setattr(credentials.secretstorage, 'dbus_init', no_service)
    with pytest.raises(credentials.MissingCredential, match = 'is a Secret Service'):
        credentials.tiingo_api_key()
