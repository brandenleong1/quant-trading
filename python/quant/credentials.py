"""Keys for the data providers and the broker, read from the OS keyring, never from a file in the repository.

The keyring is the freedesktop Secret Service (KWallet or GNOME Keyring). An entry is found by its `service` and
`name` attributes, so those must match. Store each key once, on the machine that runs the experiments:

    secret-tool store --label="Alpaca paper key ID" service alpaca-paper name key-id
    secret-tool store --label="Alpaca paper secret" service alpaca-paper name secret
    secret-tool store --label="Tiingo API key" service tiingo name api-key
"""

from contextlib import closing
from dataclasses import dataclass, field

import secretstorage
from secretstorage.exceptions import SecretStorageException

ALPACA_PAPER_SERVICE = 'alpaca-paper'
TIINGO_SERVICE = 'tiingo'


class MissingCredential(Exception):
    pass


@dataclass(frozen = True)
class AlpacaCredentials:
    key_id: str = field(repr = False)
    secret_key: str = field(repr = False)


def alpaca_paper_credentials() -> AlpacaCredentials:
    return AlpacaCredentials(
        key_id = _secret(ALPACA_PAPER_SERVICE, 'key-id'),
        secret_key = _secret(ALPACA_PAPER_SERVICE, 'secret'),
    )


def tiingo_api_key() -> str:
    return _secret(TIINGO_SERVICE, 'api-key')


def _secret(service: str, name: str) -> str:
    try:
        value = _lookup({'service': service, 'name': name})
    except SecretStorageException as error:
        raise MissingCredential(
            f"can't read {service} {name} from the keyring ({error}); "
            "is a Secret Service (KWallet or GNOME Keyring) running and unlocked?"
        ) from error
    if not value:
        raise MissingCredential(
            f'no {service} {name} in the keyring; store it with: '
            f'secret-tool store --label="{service} {name}" service {service} name {name}'
        )
    return value


def _lookup(attributes: dict[str, str]) -> str | None:
    """The secret of the first entry with these attributes, or None. Asks the user to unlock the keyring if needed."""
    with closing(secretstorage.dbus_init()) as connection:
        entry = next(iter(secretstorage.search_items(connection, attributes)), None)
        if entry is None:
            return None
        if entry.is_locked():
            entry.unlock()  # if the user dismisses the prompt, get_secret raises LockedException
        return entry.get_secret().decode()
