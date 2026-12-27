"""Keys for the data providers and the broker, read from the OS keyring, never from a file in the repository.

The keyring is the freedesktop Secret Service (KWallet or GNOME Keyring). An entry is found by its `service` and
`username` attributes, so those names matter. Store each key once, on the machine that runs the experiments:

    secret-tool store --label="Alpaca paper key ID" service alpaca-paper username key-id
    secret-tool store --label="Alpaca paper secret" service alpaca-paper username secret
    secret-tool store --label="Tiingo API key" service tiingo username api-key
"""

from dataclasses import dataclass, field

import keyring
from keyring.errors import KeyringError

ALPACA_PAPER_SERVICE = "alpaca-paper"
TIINGO_SERVICE = "tiingo"


class MissingCredential(Exception):
    pass


@dataclass(frozen=True)
class AlpacaCredentials:
    key_id: str = field(repr=False)
    secret_key: str = field(repr=False)


def alpaca_paper_credentials() -> AlpacaCredentials:
    return AlpacaCredentials(
        key_id=_secret(ALPACA_PAPER_SERVICE, "key-id"),
        secret_key=_secret(ALPACA_PAPER_SERVICE, "secret"),
    )


def tiingo_api_key() -> str:
    return _secret(TIINGO_SERVICE, "api-key")


def _secret(service: str, username: str) -> str:
    try:
        value = keyring.get_password(service, username)
    except KeyringError as error:
        raise MissingCredential(
            f"can't read {service} {username} from the keyring ({error}); "
            "is a Secret Service (KWallet or GNOME Keyring) running?"
        ) from error
    if not value:
        raise MissingCredential(
            f"no {service} {username} in the keyring; store it with: "
            f'secret-tool store --label="{service} {username}" service {service} username {username}'
        )
    return value
