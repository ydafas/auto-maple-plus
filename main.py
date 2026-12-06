"""The central program that ties all the modules together."""

import os
import sys
import time
import ctypes


def ensure_admin():
    """
    MapleStory runs elevated, and Windows blocks a normal process from seeing key
    presses made in an elevated window or sending keys to it. So F4 and the other
    hotkeys only work while the game is focused if Auto Maple runs as Administrator.
    Relaunches this script elevated (one UAC prompt) unless --no-elevate is passed.
    """

    if os.name != 'nt' or '--no-elevate' in sys.argv:
        return
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return
    except OSError:
        return
    here = os.path.dirname(os.path.abspath(__file__))
    extra = ' '.join(f"'{a}'" for a in sys.argv[1:])
    # Run inside a PowerShell window that stays open, so errors stay readable
    command = (f"-NoExit -Command \"Set-Location -LiteralPath '{here}'; "
               f"& '{sys.executable}' main.py --no-elevate {extra}\"")
    print('[~] Restarting as Administrator so hotkeys work while MapleStory is focused...')
    result = ctypes.windll.shell32.ShellExecuteW(None, 'runas', 'powershell.exe', command, here, 1)
    if result > 32:
        sys.exit(0)
    print('[!] Could not restart as Administrator (UAC prompt declined?).\n'
          '    Hotkeys like F4 will only work while the Auto Maple window is focused.\n'
          '    Start PowerShell with "Run as administrator" and run python main.py from there.')


ensure_admin()

from src.modules.bot import Bot
from src.modules.capture import Capture
from src.modules.notifier import Notifier
from src.modules.watcher import Watcher
from src.modules.listener import Listener
from src.modules.potions import Potions
from src.modules.explorer import Explorer
from src.modules.gui import GUI


bot = Bot()
capture = Capture()
notifier = Notifier()
listener = Listener()
watcher = Watcher()
potions = Potions()
explorer = Explorer()

bot.start()
while not bot.ready:
    time.sleep(0.01)

capture.start()
while not capture.ready:
    time.sleep(0.01)

notifier.start()
while not notifier.ready:
    time.sleep(0.01)

watcher.start()
while not watcher.ready:
    time.sleep(0.01)      

potions.start()
while not potions.ready:
    time.sleep(0.01)

explorer.start()
while not explorer.ready:
    time.sleep(0.01)

listener.start()
while not listener.ready:
    time.sleep(0.01)

print('\n[~] Successfully initialized Auto Maple')

gui = GUI()
gui.start()
