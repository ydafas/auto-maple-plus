"""
Secure storage for login secrets (password, 2nd password, 2FA secret key).

Secrets are kept in the operating system's credential store through the `keyring`
package (Windows Credential Manager on Windows), never in the plain pickle files under
.settings/. If keyring is not available, secrets are not saved at all.
"""

SERVICE = 'AutoMapleClassic'

try:
    import keyring
    from keyring.errors import KeyringError, PasswordDeleteError
except ImportError:             # pragma: no cover - depends on the environment
    keyring = None
    KeyringError = PasswordDeleteError = Exception

_warned = False


def available():
    """Returns True if a credential store can be used."""

    return keyring is not None


def _warn():
    global _warned
    if not _warned:
        print('[!] The keyring package is not installed, so login secrets cannot be saved. '
              'Run: python -m pip install keyring')
        _warned = True


def get(name):
    """Returns the secret called NAME, or '' if it is not set."""

    if not available():
        _warn()
        return ''
    try:
        return keyring.get_password(SERVICE, name) or ''
    except KeyringError as e:
        print(f'[!] Could not read {name} from the credential store: {e}')
        return ''


def set(name, value):
    """Stores VALUE as the secret NAME. An empty value deletes the secret."""

    if not available():
        _warn()
        return False
    try:
        if value:
            keyring.set_password(SERVICE, name, value)
        else:
            try:
                keyring.delete_password(SERVICE, name)
            except PasswordDeleteError:
                pass                # Nothing stored yet
        return True
    except KeyringError as e:
        print(f'[!] Could not save {name} to the credential store: {e}')
        return False
