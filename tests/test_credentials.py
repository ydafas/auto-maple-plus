"""Login secrets go to the credential store and never stay in the .settings pickle."""

import os
import pickle

import keyring
import pytest
from keyring.backend import KeyringBackend


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.store = {}

    def get_password(self, service, username):
        return self.store.get((service, username))

    def set_password(self, service, username, password):
        self.store[(service, username)] = password

    def delete_password(self, service, username):
        from keyring.errors import PasswordDeleteError
        if (service, username) not in self.store:
            raise PasswordDeleteError(username)
        del self.store[(service, username)]


@pytest.fixture
def memory_keyring():
    previous = keyring.get_keyring()
    backend = MemoryKeyring()
    keyring.set_keyring(backend)
    yield backend
    keyring.set_keyring(previous)


@pytest.fixture
def automation_params(tmp_path, monkeypatch):
    pytest.importorskip('tkinter')
    from src.gui.automation import main as automation_gui
    monkeypatch.setattr(automation_gui.AutomationParams, 'DIRECTORY', str(tmp_path))

    def make():
        return automation_gui.AutomationParams('Automation Settings', directory=str(tmp_path))
    return make


def test_secret_round_trip(memory_keyring, automation_params, tmp_path):
    params = automation_params()
    params.set('auto_login_pw1', 'hunter2')
    params.save_config()

    assert params.get('auto_login_pw1') == 'hunter2'
    with open(tmp_path / 'Automation Settings', 'rb') as f:
        on_disk = pickle.load(f)
    assert on_disk['auto_login_pw1'] == ''


def test_plaintext_secrets_are_migrated(memory_keyring, automation_params, tmp_path):
    legacy = {'auto_login_pw1': 'oldpass', 'auto_2ndPW_pw2': 'NULL',
              'auto_2FA_secretkey': 'JBSWY3DPEHPK3PXP', 'auto_world': 'aquila'}
    with open(tmp_path / 'Automation Settings', 'wb') as f:
        pickle.dump(legacy, f)

    params = automation_params()
    assert params.get('auto_login_pw1') == 'oldpass'
    assert params.get('auto_2FA_secretkey') == 'JBSWY3DPEHPK3PXP'
    assert params.get('auto_2ndPW_pw2') == ''

    with open(tmp_path / 'Automation Settings', 'rb') as f:
        on_disk = pickle.load(f)
    for key in ('auto_login_pw1', 'auto_2ndPW_pw2', 'auto_2FA_secretkey'):
        assert on_disk[key] == '', key
    assert on_disk['auto_world'] == 'aquila'
