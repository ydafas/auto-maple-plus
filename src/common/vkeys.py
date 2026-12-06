"""
Low-level keyboard and mouse input.

Command books and the bot press keys through this module only. Two backends exist:

    'interception'  The Interception kernel driver (via the interception-python package).
                    Needs the driver installed with admin rights.
    'sendinput'     Standard Windows SendInput, no driver needed. This is the original
                    Auto Maple input method.

INPUT_BACKEND = 'auto' uses Interception when its driver is installed and falls back to
SendInput otherwise, so the driver is optional.

This module keeps the original Auto Maple API (press, key_down, key_up, click), so command
books written for upstream Auto Maple work unchanged.
"""

import ctypes
import sys
import time
from random import random
from src.common import utils

# 'auto', 'interception' or 'sendinput'
INPUT_BACKEND = 'auto'

# https://learn.microsoft.com/windows/win32/inputdev/virtual-key-codes
KEY_MAP = {
    'left': 0x25, 'up': 0x26, 'right': 0x27, 'down': 0x28,      # Arrow keys

    'backspace': 0x08, 'tab': 0x09, 'enter': 0x0D,              # Special keys
    'shift': 0x10, 'ctrl': 0x11, 'alt': 0x12, 'caps lock': 0x14, 'esc': 0x1B,
    'space': 0x20, 'page up': 0x21, 'page down': 0x22, 'end': 0x23, 'home': 0x24,
    'insert': 0x2D, 'delete': 0x2E,

    **{str(n): 0x30 + n for n in range(10)},                     # Numbers
    **{chr(c): c - 32 for c in range(ord('a'), ord('z') + 1)},  # Letters (VK = uppercase ASCII)
    **{f'f{n}': 0x6F + n for n in range(1, 13)},                 # Function keys
    'num lock': 0x90, 'scroll lock': 0x91,

    ';': 0xBA, '=': 0xBB, ',': 0xBC, '-': 0xBD, '.': 0xBE,     # Punctuation
    '/': 0xBF, '`': 0xC0, '[': 0xDB, '\\': 0xDC, ']': 0xDD, "'": 0xDE,
}

# Key names the interception package spells differently.
_INTERCEPTION_ALIASES = {
    'page up': 'pageup',
    'page down': 'pagedown',
    'caps lock': 'capslock',
    'num lock': 'numlock',
    'scroll lock': 'scrolllock',
}

_backend = None         # Resolved backend name
_interception = None    # The interception module, once loaded
_user32 = None


def normalize(key):
    """Lower-cases KEY and checks it is a known key name. Returns None if it is not."""

    key = str(key).lower()
    if key not in KEY_MAP:
        print(f"[!] Invalid keyboard input: '{key}'.")
        return None
    return key


def backend():
    """Resolves and returns the active backend name ('interception' or 'sendinput')."""

    global _backend, _interception
    if _backend is not None:
        return _backend

    if INPUT_BACKEND in ('auto', 'interception'):
        try:
            import interception
            interception.auto_capture_devices(keyboard=True, mouse=True)
            _interception = interception
            _backend = 'interception'
            print('[~] Input backend: Interception driver')
            return _backend
        except Exception as e:      # Package missing or driver not installed
            if INPUT_BACKEND == 'interception':
                raise RuntimeError(
                    'INPUT_BACKEND is set to "interception" but the driver could not be used. '
                    'Install the Interception driver or set INPUT_BACKEND to "auto".'
                ) from e

    _backend = 'sendinput'
    print('[~] Input backend: Windows SendInput')
    return _backend


#################################
#      SendInput (Windows)      #
#################################
def _sendinput_setup():
    """Builds the ctypes structures for SendInput. Only runs on Windows."""

    global _user32, _Input, _KeyboardInput
    if _user32 is not None:
        return
    if sys.platform != 'win32':
        raise OSError('SendInput is only available on Windows.')

    from ctypes import wintypes
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    wintypes.ULONG_PTR = wintypes.WPARAM

    class KeyboardInput(ctypes.Structure):
        _fields_ = (('wVk', wintypes.WORD), ('wScan', wintypes.WORD),
                    ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD),
                    ('dwExtraInfo', wintypes.ULONG_PTR))

    class MouseInput(ctypes.Structure):
        _fields_ = (('dx', wintypes.LONG), ('dy', wintypes.LONG),
                    ('mouseData', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                    ('time', wintypes.DWORD), ('dwExtraInfo', wintypes.ULONG_PTR))

    class HardwareInput(ctypes.Structure):
        _fields_ = (('uMsg', wintypes.DWORD), ('wParamL', wintypes.WORD),
                    ('wParamH', wintypes.WORD))

    class Input(ctypes.Structure):
        class _I(ctypes.Union):
            _fields_ = (('ki', KeyboardInput), ('mi', MouseInput), ('hi', HardwareInput))
        _anonymous_ = ('_i',)
        _fields_ = (('type', wintypes.DWORD), ('_i', _I))

    def err_check(result, _, args):
        if result == 0:
            raise ctypes.WinError(ctypes.get_last_error())
        return args

    user32.SendInput.errcheck = err_check
    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int)
    _user32, _Input, _KeyboardInput = user32, Input, KeyboardInput


# Keys that share a scan code with a numpad key and are told apart by the "extended"
# flag: arrows, Insert/Delete/Home/End/Page Up/Page Down, right Ctrl/Alt, Num Lock,
# numpad divide. Without the flag, games that read scan codes see Left as Numpad 4.
EXTENDED_VKS = frozenset({0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E,
                          0xA3, 0xA5, 0x90, 0x6F})
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002


def key_flags(vk, up):
    """SendInput flags for virtual-key VK."""

    flags = KEYEVENTF_KEYUP if up else 0
    if vk in EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    return flags


def _send_key(key, up):
    _sendinput_setup()
    vk = KEY_MAP[key]
    scan = _user32.MapVirtualKeyExW(vk, 0, 0)   # MAPVK_VK_TO_VSC
    flags = key_flags(vk, up)
    event = _Input(type=1, ki=_KeyboardInput(wVk=vk, wScan=scan, dwFlags=flags))
    _user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event))


#################################
#          Public API           #
#################################
@utils.run_if_enabled
def key_down(key):
    """Holds KEY down. Skipped while the bot is paused."""

    key = normalize(key)
    if key is None:
        return
    if backend() == 'interception':
        _interception.key_down(_INTERCEPTION_ALIASES.get(key, key), delay=0)
    else:
        _send_key(key, up=False)


def key_up(key):
    """
    Releases KEY. Runs even while the bot is paused, so no key is left held down
    when the bot stops.
    """

    key = normalize(key)
    if key is None:
        return
    if backend() == 'interception':
        _interception.key_up(_INTERCEPTION_ALIASES.get(key, key), delay=0)
    else:
        _send_key(key, up=True)


@utils.run_if_enabled
def press(key, n=1, down_time=0.05, up_time=0.1):
    """
    Presses KEY N times, holding it for about DOWN_TIME seconds and waiting about
    UP_TIME seconds between presses. Timings are randomized by +/-20%.
    """

    for _ in range(int(n)):
        key_down(key)
        time.sleep(down_time * (0.8 + 0.4 * random()))
        key_up(key)
        time.sleep(up_time * (0.8 + 0.4 * random()))


@utils.run_if_enabled
def click(position, button='left'):
    """Clicks BUTTON ('left' or 'right') at screen POSITION (x, y)."""

    if button not in ('left', 'right'):
        print(f"[!] '{button}' is not a valid mouse button.")
        return
    if backend() == 'interception':
        _interception.click(int(position[0]), int(position[1]), button=button)
        return

    _sendinput_setup()
    down, up = (0x0002, 0x0004) if button == 'left' else (0x0008, 0x0010)
    _user32.SetCursorPos(int(position[0]), int(position[1]))
    _user32.mouse_event(down, 0, 0, 0, 0)
    _user32.mouse_event(up, 0, 0, 0, 0)
