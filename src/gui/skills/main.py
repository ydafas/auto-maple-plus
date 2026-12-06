"""'Skills & Potions' tab: edit the active character's skills, buffs and potion rules."""

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import cv2
from PIL import Image, ImageTk

from src.common import config, skill_profile, vkeys
from src.common.interfaces import Configurable
from src.gui.interfaces import Frame, LabelFrame, Tab

# Tk key names -> Auto Maple key names (used by the "Detect" button)
TK_KEYSYMS = {
    'Control_L': 'ctrl', 'Control_R': 'ctrl', 'Alt_L': 'alt', 'Alt_R': 'alt',
    'Shift_L': 'shift', 'Shift_R': 'shift', 'Return': 'enter', 'Escape': 'esc',
    'BackSpace': 'backspace', 'Tab': 'tab', 'Prior': 'page up', 'Next': 'page down',
    'Home': 'home', 'End': 'end', 'Insert': 'insert', 'Delete': 'delete',
    'Left': 'left', 'Right': 'right', 'Up': 'up', 'Down': 'down', 'space': 'space',
    'semicolon': ';', 'equal': '=', 'comma': ',', 'minus': '-', 'period': '.',
    'slash': '/', 'grave': '`', 'bracketleft': '[', 'backslash': '\\',
    'bracketright': ']', 'apostrophe': "'", 'Caps_Lock': 'caps lock',
}

COLUMNS = (('name', 'Skill', 150), ('key', 'Key', 70), ('type', 'Type', 70),
           ('duration', 'Duration (s)', 85), ('cooldown', 'Cooldown (s)', 85),
           ('cast_time', 'Cast (s)', 60), ('enabled', 'On', 40))


def keysym_to_key(keysym):
    """Converts a Tk keysym to an Auto Maple key name, or None if unsupported."""

    if keysym in TK_KEYSYMS:
        return TK_KEYSYMS[keysym]
    key = keysym.lower()
    return key if key in vkeys.KEY_MAP else None


class ActiveProfile(Configurable):
    DEFAULT_CONFIG = {'active': skill_profile.DEFAULT_PROFILE}


class Skills(Tab):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Skills & Potions', **kwargs)

        self.settings = ActiveProfile('skill_profile')
        self.profile_name = tk.StringVar(value=self.settings.get('active'))
        skill_profile.state.activate(self.profile_name.get())
        self.profile = skill_profile.state.profile

        self._build_profile_row()
        self.skills_frame = SkillsTable(self)
        self.skills_frame.pack(side=tk.TOP, fill='both', expand=True, padx=5, pady=5)
        self.potions_frame = PotionSettings(self)
        self.potions_frame.pack(side=tk.TOP, fill='x', padx=5, pady=5)
        self.refresh()
        self.after(1500, self._autosave)

    def _autosave(self):
        """Saves changes on its own a moment after they are made, so nothing is lost."""

        try:
            jump = self.jump_key.get().strip().lower()
            potions = self.potions_frame.collect(quiet=True)
            if jump in vkeys.KEY_MAP and potions is not None:
                changed = (jump != self.profile.get('jump_key')
                           or self.skills_frame.skills != self.profile.get('skills')
                           or potions != self.profile.get('potions'))
                if changed:
                    self.save()
        finally:
            self.after(1500, self._autosave)

    def _build_profile_row(self):
        row = LabelFrame(self, 'Profile')
        row.pack(side=tk.TOP, fill='x', padx=5, pady=5)
        inner = Frame(row)
        inner.pack(fill='x', padx=5, pady=5)

        tk.Label(inner, text='Profile:').pack(side=tk.LEFT)
        self.profile_box = ttk.Combobox(inner, textvariable=self.profile_name, width=24,
                                        values=skill_profile.list_profiles(), state='readonly')
        self.profile_box.pack(side=tk.LEFT, padx=5)
        self.profile_box.bind('<<ComboboxSelected>>', lambda e: self.load_profile())
        tk.Button(inner, text='New', command=self.new_profile).pack(side=tk.LEFT, padx=2)
        tk.Button(inner, text='Save', command=self.save).pack(side=tk.LEFT, padx=2)

        tk.Label(inner, text='Jump key:').pack(side=tk.LEFT, padx=(15, 2))
        self.jump_key = tk.StringVar()
        tk.Entry(inner, textvariable=self.jump_key, width=8).pack(side=tk.LEFT)

    def refresh(self):
        self.profile_box['values'] = skill_profile.list_profiles()
        self.jump_key.set(self.profile.get('jump_key', 'alt'))
        self.skills_frame.show(self.profile['skills'])
        self.potions_frame.show(self.profile['potions'])

    def load_profile(self):
        name = self.profile_name.get()
        skill_profile.state.activate(name)
        self.profile = skill_profile.state.profile
        self.settings.set('active', name)
        self.settings.save_config()
        self.refresh()

    def new_profile(self):
        name = simpledialog.askstring('New profile', 'Profile name (letters, numbers, _ or -):',
                                      parent=self)
        if not name:
            return
        name = ''.join(c for c in name.strip() if c.isalnum() or c in '_-')
        if not name:
            return
        if name in skill_profile.list_profiles():
            messagebox.showerror('New profile', f"A profile called '{name}' already exists.")
            return
        skill_profile.save(name, {'name': name, 'jump_key': self.jump_key.get() or 'alt'})
        self.profile_name.set(name)
        self.load_profile()

    def save(self):
        jump = self.jump_key.get().strip().lower()
        if jump not in vkeys.KEY_MAP:
            messagebox.showerror('Save profile', f"'{jump}' is not a valid jump key.")
            return
        potions = self.potions_frame.collect()
        if potions is None:
            return
        self.profile['jump_key'] = jump
        self.profile['skills'] = self.skills_frame.skills
        self.profile['potions'] = potions
        skill_profile.save(self.profile_name.get(), self.profile)
        skill_profile.state.reload()
        self.profile = skill_profile.state.profile
        self.refresh()
        print(f"[~] Saved skill profile '{self.profile_name.get()}'")


class SkillsTable(LabelFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Skills', **kwargs)
        self.skills = []

        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLUMNS], show='headings', height=9)
        for key, title, width in COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor=tk.CENTER if key != 'name' else tk.W)
        self.tree.pack(side=tk.TOP, fill='both', expand=True, padx=5, pady=5)
        self.tree.bind('<Double-1>', lambda e: self.edit())

        buttons = Frame(self)
        buttons.pack(side=tk.TOP, pady=(0, 5))
        for text, command in (('Add', self.add), ('Edit', self.edit), ('Remove', self.remove),
                              ('Move up', lambda: self.move(-1)),
                              ('Move down', lambda: self.move(1))):
            tk.Button(buttons, text=text, width=9, command=command).pack(side=tk.LEFT, padx=2)
        tk.Label(self, text='Attacks: the first enabled one is the default. Buffs recast '
                            'on their own. Changes save automatically.',
                 fg='gray30').pack(side=tk.TOP, pady=(0, 5))

    def show(self, skills):
        self.skills = [dict(s) for s in skills]
        self._redraw()

    def _redraw(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for i, s in enumerate(self.skills):
            duration = s['duration'] if s['type'] == 'buff' else ''
            self.tree.insert('', tk.END, iid=str(i), values=(
                s['name'], s['key'] or '(none)', s['type'], duration, s['cooldown'],
                s['cast_time'], 'Yes' if s['enabled'] else 'No'))
        if select is not None and 0 <= select < len(self.skills):
            self.tree.selection_set(str(select))

    def _selected(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def add(self):
        SkillDialog(self, skill_profile.new_skill(), self._on_added)

    def _on_added(self, skill):
        self.skills.append(skill)
        self._redraw(len(self.skills) - 1)

    def edit(self):
        index = self._selected()
        if index is None:
            return

        def done(skill):
            self.skills[index] = skill
            self._redraw(index)
        SkillDialog(self, dict(self.skills[index]), done)

    def remove(self):
        index = self._selected()
        if index is not None and messagebox.askyesno(
                'Remove skill', f"Remove '{self.skills[index]['name']}'?", parent=self):
            del self.skills[index]
            self._redraw()

    def move(self, offset):
        index = self._selected()
        if index is None or not 0 <= index + offset < len(self.skills):
            return
        self.skills[index], self.skills[index + offset] = self.skills[index + offset], self.skills[index]
        self._redraw(index + offset)


class SkillDialog(tk.Toplevel):
    def __init__(self, parent, skill, on_save):
        super().__init__(parent)
        self.title('Skill')
        self.resizable(False, False)
        self.grab_set()
        self.on_save = on_save
        self.skill = skill

        self.vars = {
            'name': tk.StringVar(value=skill['name']),
            'key': tk.StringVar(value=skill['key']),
            'type': tk.StringVar(value=skill['type']),
            'duration': tk.StringVar(value=str(skill['duration'])),
            'cooldown': tk.StringVar(value=str(skill['cooldown'])),
            'cast_time': tk.StringVar(value=str(skill['cast_time'])),
            'presses': tk.StringVar(value=str(skill['presses'])),
            'notes': tk.StringVar(value=skill.get('notes', '')),
        }
        self.enabled = tk.BooleanVar(value=skill['enabled'])

        rows = (('Name', 'name'), ('Key', 'key'), ('Type', 'type'),
                ('Buff duration (s)', 'duration'), ('Cooldown (s)', 'cooldown'),
                ('Cast time (s)', 'cast_time'), ('Presses per use', 'presses'), ('Notes', 'notes'))
        for r, (label, field) in enumerate(rows):
            tk.Label(self, text=label + ':').grid(row=r, column=0, sticky=tk.E, padx=5, pady=3)
            if field == 'type':
                widget = ttk.Combobox(self, textvariable=self.vars[field],
                                      values=skill_profile.SKILL_TYPES, state='readonly', width=22)
            else:
                widget = tk.Entry(self, textvariable=self.vars[field], width=25)
            widget.grid(row=r, column=1, sticky=tk.W, padx=5, pady=3)
            if field == 'key':
                self.detect_btn = tk.Button(self, text='Detect', command=self._detect)
                self.detect_btn.grid(row=r, column=2, padx=5)

        tk.Checkbutton(self, text='Enabled', variable=self.enabled).grid(
            row=len(rows), column=1, sticky=tk.W, padx=5)
        buttons = Frame(self)
        buttons.grid(row=len(rows) + 1, column=0, columnspan=3, pady=8)
        tk.Button(buttons, text='OK', width=10, command=self._ok).pack(side=tk.LEFT, padx=5)
        tk.Button(buttons, text='Cancel', width=10, command=self.destroy).pack(side=tk.LEFT, padx=5)

    def _detect(self):
        self.detect_btn.config(text='Press a key...')
        self.focus_set()
        self.bind('<Key>', self._on_key)

    def _on_key(self, event):
        key = keysym_to_key(event.keysym)
        self.unbind('<Key>')
        self.detect_btn.config(text='Detect')
        if key:
            self.vars['key'].set(key)
        else:
            messagebox.showwarning('Detect key', f"'{event.keysym}' is not supported.", parent=self)

    def _ok(self):
        key = self.vars['key'].get().strip().lower()
        if key and key not in vkeys.KEY_MAP:
            messagebox.showerror('Skill', f"'{key}' is not a valid key.", parent=self)
            return
        try:
            skill = skill_profile.new_skill(
                name=self.vars['name'].get().strip() or 'Unnamed skill',
                key=key,
                type=self.vars['type'].get(),
                duration=float(self.vars['duration'].get() or 0),
                cooldown=float(self.vars['cooldown'].get() or 0),
                cast_time=float(self.vars['cast_time'].get() or 0),
                presses=max(1, int(float(self.vars['presses'].get() or 1))),
                enabled=self.enabled.get(),
                notes=self.vars['notes'].get().strip(),
            )
        except ValueError:
            messagebox.showerror('Skill', 'Duration, cooldown, cast time and presses must be numbers.',
                                 parent=self)
            return
        self.on_save(skill)
        self.destroy()


class PotionSettings(LabelFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Potions', **kwargs)
        self.enabled = tk.BooleanVar()
        self.interval = tk.StringVar()
        self.vars = {}

        top = Frame(self)
        top.pack(side=tk.TOP, fill='x', padx=5, pady=5)
        tk.Checkbutton(top, text='Auto-potion while the bot is running',
                       variable=self.enabled).pack(side=tk.LEFT)
        tk.Label(top, text='Check every (s):').pack(side=tk.LEFT, padx=(15, 2))
        tk.Entry(top, textvariable=self.interval, width=5).pack(side=tk.LEFT)

        grid = Frame(self)
        grid.pack(side=tk.TOP, padx=5, pady=5)
        headers = ('', 'Potion key', 'Use below (%)', 'Cooldown (s)', "Bar region (or 'auto')", '', 'Now')
        for c, text in enumerate(headers):
            tk.Label(grid, text=text).grid(row=0, column=c, padx=4)
        self.readings = {}
        for r, bar in enumerate(('hp', 'mp'), start=1):
            self.vars[bar] = {k: tk.StringVar() for k in ('key', 'threshold', 'cooldown', 'region')}
            tk.Label(grid, text=bar.upper()).grid(row=r, column=0, padx=4)
            tk.Entry(grid, textvariable=self.vars[bar]['key'], width=8).grid(row=r, column=1, padx=4)
            tk.Entry(grid, textvariable=self.vars[bar]['threshold'], width=6).grid(row=r, column=2, padx=4)
            tk.Entry(grid, textvariable=self.vars[bar]['cooldown'], width=6).grid(row=r, column=3, padx=4)
            tk.Entry(grid, textvariable=self.vars[bar]['region'], width=18).grid(row=r, column=4, padx=4)
            tk.Button(grid, text='Pick', command=lambda b=bar: self.pick_region(b)).grid(row=r, column=5)
            self.readings[bar] = tk.StringVar(value='-')
            tk.Label(grid, textvariable=self.readings[bar], width=6).grid(row=r, column=6)

        bottom = Frame(self)
        bottom.pack(side=tk.TOP, pady=(0, 5))
        tk.Button(bottom, text='Read bars now', command=self.read_now).pack(side=tk.LEFT, padx=4)
        tk.Label(bottom, text="'auto' finds each bar from its HP/MP label. 'Pick' sets a box "
                              "by hand. Changes save automatically.", fg='gray30').pack(side=tk.LEFT, padx=4)

    def show(self, potions):
        self.enabled.set(potions['enabled'])
        self.interval.set(str(potions.get('check_interval', 0.5)))
        for bar in ('hp', 'mp'):
            rule = potions[bar]
            self.vars[bar]['key'].set(rule['key'])
            self.vars[bar]['threshold'].set(str(rule['threshold']))
            self.vars[bar]['cooldown'].set(str(rule['cooldown']))
            region = [int(v) for v in rule['region']]
            self.vars[bar]['region'].set('auto' if not any(region) else ', '.join(map(str, region)))

    def collect(self, quiet=False):
        """
        Validates the form and returns the potions dict, or None after showing an error
        (no error is shown when QUIET, e.g. while the user is still typing).
        """

        try:
            potions = {'enabled': self.enabled.get(),
                       'check_interval': float(self.interval.get() or 0.5)}
            for bar in ('hp', 'mp'):
                key = self.vars[bar]['key'].get().strip().lower()
                if key and key not in vkeys.KEY_MAP:
                    raise ValueError(f"'{key}' is not a valid {bar.upper()} potion key.")
                text = self.vars[bar]['region'].get().replace(' ', '').lower()
                if text in ('', 'auto'):
                    region = list(skill_profile.EMPTY_REGION)
                else:
                    region = [int(float(v)) for v in text.split(',')]
                    if len(region) != 4:
                        raise ValueError(f"{bar.upper()} bar region needs 4 numbers (x, y, w, h) or 'auto'.")
                potions[bar] = {'key': key,
                                'threshold': float(self.vars[bar]['threshold'].get()),
                                'cooldown': float(self.vars[bar]['cooldown'].get()),
                                'region': region}
        except ValueError as e:
            if not quiet:
                messagebox.showerror('Potions', str(e) if str(e) else 'Check the potion numbers.')
            return None
        return potions

    def read_now(self):
        if config.capture is None or config.capture.frame is None:
            messagebox.showinfo('Read bars', 'No game screen captured yet.')
            return
        potions = self.collect()
        if potions is None:
            return
        from src.detection import bars
        frame = config.capture.frame
        for bar, reader in (('hp', bars.read_hp), ('mp', bars.read_mp)):
            value = reader(frame, potions[bar]['region'])
            self.readings[bar].set('-' if value is None else f'{value:.0%}')

    def pick_region(self, bar):
        if config.capture is None or config.capture.frame is None:
            messagebox.showinfo('Pick region', 'No game screen captured yet. Start the game first.')
            return
        RegionPicker(self, config.capture.frame.copy(), bar.upper(),
                     lambda region: self.vars[bar]['region'].set(', '.join(map(str, region))))


class RegionPicker(tk.Toplevel):
    """Shows a screenshot; drag a rectangle to choose a region in game-window pixels."""

    MAX_WIDTH = 1100

    def __init__(self, parent, frame, label, on_pick):
        super().__init__(parent)
        self.title(f'Drag a box around the {label} bar, then close this window')
        self.grab_set()
        self.on_pick = on_pick
        self.region = None

        height, width = frame.shape[:2]
        self.scale = min(1.0, self.MAX_WIDTH / width)
        rgb = cv2.cvtColor(frame[:, :, :3], cv2.COLOR_BGR2RGB)
        if self.scale < 1.0:
            rgb = cv2.resize(rgb, (int(width * self.scale), int(height * self.scale)),
                             interpolation=cv2.INTER_AREA)
        self.photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.canvas = tk.Canvas(self, width=self.photo.width(), height=self.photo.height(),
                                cursor='crosshair', highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        self.rect = None
        self.start = None
        self.canvas.bind('<ButtonPress-1>', self._press)
        self.canvas.bind('<B1-Motion>', self._drag)
        self.canvas.bind('<ButtonRelease-1>', self._release)
        self.protocol('WM_DELETE_WINDOW', self._close)

    def _press(self, e):
        self.start = (e.x, e.y)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(e.x, e.y, e.x, e.y, outline='yellow', width=2)

    def _drag(self, e):
        if self.rect:
            self.canvas.coords(self.rect, self.start[0], self.start[1], e.x, e.y)

    def _release(self, e):
        x1, x2 = sorted((self.start[0], e.x))
        y1, y2 = sorted((self.start[1], e.y))
        s = self.scale
        self.region = [int(x1 / s), int(y1 / s), max(1, int((x2 - x1) / s)), max(1, int((y2 - y1) / s))]

    def _close(self):
        if self.region:
            self.on_pick(self.region)
        self.destroy()
