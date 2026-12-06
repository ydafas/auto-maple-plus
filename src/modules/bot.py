"""An interpreter that reads and executes user-created routines."""

import threading
import time
from src.common import classic, config, utils
from src.common.vkeys import press
from src.routine.routine import Routine
from src.command_book.command_book import CommandBook
from src.routine.components import Point
from src.common.interfaces import Configurable


class Bot(Configurable):
    """A class that interprets and executes user-defined routines."""

    DEFAULT_CONFIG = {
        'NPC/Gather': 'y',
        'Feed pet': '9',
        'Cash Shop': '`',
        '2x EXP Buff': '7',
        'Mushroom Buff': '8',
        'Additional EXP Buff': '9',
        'Gold Pot': '10',
        'Wealth Acquisition': '-'
    }

    def __init__(self):
        """Loads a user-defined routine on start up and initializes this Bot's main thread."""

        super().__init__('keybindings')
        config.bot = self

        self.rune_active = False
        self.rune_pos = (0, 0)
        self.rune_closest_pos = (0, 0)      # Location of the Point closest to rune
        self.command_book = None            # CommandBook instance
        # self.module_name = None
        # self.buff = components.Buff()

        # self.command_book = {}
        # for c in (components.Wait, components.Walk, components.Fall,
        #           components.Move, components.Adjust, components.Buff):
        #     self.command_book[c.__name__.lower()] = c

        config.routine = Routine()

        self.hwnd = None

        self.ready = False
        self.thread = threading.Thread(target=self._main)
        self.thread.daemon = True

    def start(self):
        """
        Starts this Bot object's thread.
        :return:    None
        """

        print('\n[~] Started main bot loop')
        self.thread.start()

    def _main(self):
        """
        The main body of Bot that executes the user's routine.
        :return:    None
        """
        self.ready = True
        config.listener.enabled = True
        last_fed = time.time()
        last_enteredCS = time.time()
        last_30m_expbuffed = None
        
        while True:
            exploring = config.explorer is not None and config.explorer.active()
            if config.enabled and (exploring or len(config.routine) > 0):
                # Buff and feed pets (the explorer casts profile buffs itself)
                if not exploring and self.command_book:
                    self.command_book.buff.main()
                pet_settings = config.gui.settings.pets
                auto_feed = pet_settings.auto_feed.get()
                num_pets = pet_settings.num_pets.get()

                # EXP Buff settings
                exp_buff_settings = config.gui.settings.expbuffsettings
                auto_buff_exp = exp_buff_settings.expbuff_use_toggle.get()
                expbuff_use_interval = exp_buff_settings.expbuff_use_interval.get()

                # CS reset settings
                misc_settings = config.gui.settings.miscsettings
                cs_reset_toggle = misc_settings.cs_reset_toggle.get()
                cs_reset_interval = misc_settings.cs_reset_interval.get()

                #feed pets
                now = time.time()
                if classic.enabled('pet_feeding') and auto_feed and now - last_fed > 1200 / num_pets:
                    press(self.config['Feed pet'], 1)
                    last_fed = now

                #buff exp buff
                if not classic.enabled('exp_coupon_buffs'):
                    config.gui.view.monitoringconsole.set_nextexpbuffstat("Disabled")
                elif auto_buff_exp:
                    if last_30m_expbuffed is None:
                        press(self.config['2x EXP Buff'], 1)
                        time.sleep(0.4)
                        press(self.config['Mushroom Buff'], 1)
                        time.sleep(0.4)
                        press(self.config['Additional EXP Buff'], 1)
                        time.sleep(0.4)
                        press(self.config['Gold Pot'], 1)
                        time.sleep(0.4)
                        press(self.config['Wealth Acquisition'], 1)
                        time.sleep(0.4)
                        last_30m_expbuffed = now
                    config.gui.view.monitoringconsole.set_nextexpbuffstat(str(round((expbuff_use_interval*900 - (now - last_30m_expbuffed))))+"s")
                    if now - last_30m_expbuffed > expbuff_use_interval*900 + 10:
                        press(self.config['2x EXP Buff'], 1)
                        time.sleep(0.2)
                    if now - last_30m_expbuffed > 1800 + 10:
                        press(self.config['Mushroom Buff'], 1)
                        time.sleep(0.2)
                        press(self.config['Additional EXP Buff'], 1)
                        time.sleep(0.2)
                        press(self.config['Gold Pot'], 1)
                        time.sleep(0.2)
                        last_30m_expbuffed = now
                    if now - last_30m_expbuffed > 7200 + 10:
                        press(self.config['Wealth Acquisition'], 1)
                        time.sleep(0.2)
                        last_30m_expbuffed = now
                elif auto_buff_exp == False:
                    config.gui.view.monitoringconsole.set_nextexpbuffstat("Disabled")

                # Enter cash shop to reset DC timer
                if classic.enabled('cash_shop_reset') and cs_reset_toggle:
                    config.gui.view.monitoringconsole.set_nextcsresetstat(str(round((cs_reset_interval*3600 - (now - last_enteredCS))))+"s")
                    if now - last_enteredCS > cs_reset_interval*3600:
                        print("Entering cash shop for reset")
                        from src.runesolvercore.runesolver import enterCashshop
                        enterCashshop(self)
                        last_enteredCS = now
                else:
                    config.gui.view.monitoringconsole.set_nextcsresetstat("Disabled")

                if exploring:
                    config.explorer.step()
                    continue

                # Highlight the current Point
                config.gui.view.routine.select(config.routine.index)
                config.gui.view.details.display_info(config.routine.index)

                # Execute next Point in the routine
                element = config.routine[config.routine.index]
                if classic.enabled('runes') and not config.rune_cd:
                    if self.rune_active and isinstance(element, Point) \
                            and element.location == self.rune_closest_pos:
                        self._solve_rune()
                element.execute()
                config.routine.step()
            else:
                time.sleep(0.01)

    @utils.run_if_enabled
    def _solve_rune(self):
        """
        Moves to the position of the rune and solves the arrow-key puzzle.
        :param model:   The TensorFlow model to classify with.
        :param sct:     The mss instance object with which to take screenshots.
        :return:        None
        """
        
        move = self.command_book['move']
        move(*self.rune_pos).execute()
        adjust = self.command_book['adjust']
        adjust(*self.rune_pos).execute()
        time.sleep(0.5)
        print('\nSolving rune:')
        from src.runesolvercore.runesolver import solve_rune_raw
        solve_rune_raw(self)
        self.rune_active = False

    def load_commands(self, file):
        try:
            self.command_book = CommandBook(file)
            config.gui.settings.update_class_bindings()
        except ValueError:
            pass    # Errors are printed by CommandBook
