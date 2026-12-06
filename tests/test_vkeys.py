from src.common import vkeys


def test_key_map_covers_common_keys():
    for key in ('left', 'right', 'up', 'down', 'space', 'alt', 'ctrl', 'shift',
                'a', 'z', '0', '9', 'f1', 'f12', '`', 'page up'):
        assert key in vkeys.KEY_MAP, key


def test_letter_and_function_codes():
    assert vkeys.KEY_MAP['a'] == 0x41
    assert vkeys.KEY_MAP['z'] == 0x5A
    assert vkeys.KEY_MAP['f1'] == 0x70
    assert vkeys.KEY_MAP['f12'] == 0x7B
    assert vkeys.KEY_MAP['5'] == 0x35


def test_normalize():
    assert vkeys.normalize('SPACE') == 'space'
    assert vkeys.normalize('not-a-key') is None


def test_arrow_and_navigation_keys_are_sent_as_extended():
    from src.common import vkeys
    for name in ('left', 'right', 'up', 'down', 'insert', 'home', 'delete', 'end',
                 'page up', 'page down'):
        vk = vkeys.KEY_MAP[name]
        assert vkeys.key_flags(vk, up=False) & vkeys.KEYEVENTF_EXTENDEDKEY, name
        assert vkeys.key_flags(vk, up=True) == vkeys.KEYEVENTF_EXTENDEDKEY | vkeys.KEYEVENTF_KEYUP
    assert vkeys.key_flags(vkeys.KEY_MAP['shift'], up=False) == 0
    assert vkeys.key_flags(vkeys.KEY_MAP['a'], up=True) == vkeys.KEYEVENTF_KEYUP
