"""'Maps & Explore' tab: learn maps, review saved ones and set up Explore mode."""

import os
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import cv2
from PIL import Image, ImageTk

from src.common import config, map_db, templates
from src.detection import monsters
from src.gui.interfaces import Frame, LabelFrame, Tab
from src.gui.skills.main import RegionPicker

SETTING_FIELDS = (
    ('h_range', 'Attack reach (px)', int),
    ('v_range', 'Max height difference (px)', int),
    ('attacks_per_target', 'Attacks per monster', int),
    ('walk_time', 'Patrol step (s)', float),
    ('platform_time', 'Time per platform (s)', float),
    ('min_area', 'Smallest monster (px area)', int),
    ('max_area', 'Largest monster (px area)', int),
    ('max_rounds_per_spot', 'Give up on a spot after (rounds)', int),
)


class Maps(Tab):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Maps & Explore', **kwargs)
        self.current = CurrentMap(self)
        self.current.pack(side=tk.TOP, fill='x', padx=5, pady=5)
        self.saved = SavedMaps(self)
        self.saved.pack(side=tk.TOP, fill='both', expand=True, padx=5, pady=5)
        self.explore = ExploreOptions(self)
        self.explore.pack(side=tk.TOP, fill='x', padx=5, pady=5)
        self.after(1000, self._poll)

    def _poll(self):
        try:
            self.current.update_view()
        finally:
            self.after(500, self._poll)


class CurrentMap(LabelFrame):
    WIDTH, HEIGHT = 300, 170

    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Current map', **kwargs)
        self.status = tk.StringVar(value='Start the game to begin')
        left = Frame(self)
        left.pack(side=tk.LEFT, padx=5, pady=5)
        self.canvas = tk.Canvas(left, width=self.WIDTH, height=self.HEIGHT, bg='black',
                                highlightthickness=0)
        self.canvas.pack()
        self.photo = None

        right = Frame(self)
        right.pack(side=tk.LEFT, fill='both', expand=True, padx=5, pady=5)
        tk.Label(right, textvariable=self.status, wraplength=300, justify=tk.LEFT).pack(anchor=tk.W)
        self.learn_btn = tk.Button(right, text='Start learning (F8)', width=22, command=self.toggle_learning)
        self.learn_btn.pack(anchor=tk.W, pady=(10, 2))
        tk.Button(right, text='Recognize map', width=22, command=self.identify).pack(anchor=tk.W, pady=2)
        tk.Label(right, fg='gray30', justify=tk.LEFT, wraplength=300, text=(
            'To learn a map: press F8, walk every platform you want the bot to use, '
            'take the ropes and jumps between them, then press F8 again. '
            'Learning again adds to what is saved.')).pack(anchor=tk.W, pady=(10, 0))

    def toggle_learning(self):
        if config.explorer is None:
            return
        if config.enabled:
            messagebox.showinfo('Learn map', 'Stop the bot (F4) before learning a map.')
            return
        config.explorer.toggle_learning()
        self.master.saved.refresh()

    def identify(self):
        if config.explorer is not None:
            config.explorer.identify(verbose=True)

    def update_view(self):
        explorer = config.explorer
        if explorer is None:
            return
        status = explorer.status
        if explorer.learning:
            status += f'\nStanding points recorded: {len(explorer.learner.grounded)}'
        self.status.set(status)
        self.learn_btn.config(text='Stop learning and save (F8)' if explorer.learning
                              else 'Start learning (F8)')
        self._draw(explorer)

    def _draw(self, explorer):
        if config.capture is None or not config.capture.minimap:
            return
        minimap = config.capture.minimap.get('minimap')
        if minimap is None:
            return
        img = cv2.cvtColor(minimap[:, :, :3], cv2.COLOR_BGR2RGB)
        h, w = img.shape[:2]
        scale = min(self.WIDTH / w, self.HEIGHT / h)
        img = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))),
                         interpolation=cv2.INTER_NEAREST)
        sw, sh = img.shape[1], img.shape[0]

        def to_px(x, y):
            return int(x * sw), int(y * sw)     # y uses the same unit as x

        record = explorer.record
        if record:
            for p in record['platforms']:
                cv2.line(img, to_px(p['x_min'], p['y']), to_px(p['x_max'], p['y']), (0, 255, 0), 2)
            for link in record['links']:
                a = map_db.platform_by_id(record, link['from'])
                b = map_db.platform_by_id(record, link['to'])
                if a and b:
                    color = (255, 255, 0) if link['kind'] == 'rope' else (255, 128, 0)
                    cv2.line(img, to_px(link['depart_x'], a['y']), to_px(link['arrive_x'], b['y']), color, 1)
        if explorer.learning:
            for _, x, y in explorer.learner.grounded[-400:]:
                cv2.circle(img, to_px(x, y), 1, (0, 200, 255), -1)
        self.photo = ImageTk.PhotoImage(Image.fromarray(img))
        self.canvas.delete('all')
        self.canvas.create_image(self.WIDTH // 2, self.HEIGHT // 2, image=self.photo)


class SavedMaps(LabelFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Saved maps', **kwargs)
        self.records = []
        self.listbox = tk.Listbox(self, height=6)
        self.listbox.pack(side=tk.TOP, fill='both', expand=True, padx=5, pady=5)
        buttons = Frame(self)
        buttons.pack(side=tk.TOP, pady=(0, 5))
        for text, cmd in (('Rename', self.rename), ('Delete', self.delete), ('Refresh', self.refresh)):
            tk.Button(buttons, text=text, width=10, command=cmd).pack(side=tk.LEFT, padx=2)
        self.refresh()

    def refresh(self):
        self.records = map_db.load_all()
        self.listbox.delete(0, tk.END)
        for r in self.records:
            self.listbox.insert(tk.END, f"{r['name']}  -  {len(r['platforms'])} platforms, "
                                        f"{len(r['links'])} moves")

    def _selected(self):
        sel = self.listbox.curselection()
        return self.records[sel[0]] if sel else None

    def rename(self):
        record = self._selected()
        if record is None:
            return
        name = simpledialog.askstring('Rename map', 'Map name:', initialvalue=record['name'], parent=self)
        if name:
            record['name'] = name.strip()
            map_db.save(record)
            if config.explorer and config.explorer.record and config.explorer.record['id'] == record['id']:
                config.explorer.record['name'] = record['name']
            self.refresh()

    def delete(self):
        record = self._selected()
        if record and messagebox.askyesno('Delete map', f"Delete everything learned for '{record['name']}'?",
                                          parent=self):
            map_db.delete(record['id'])
            if config.explorer and config.explorer.record and config.explorer.record['id'] == record['id']:
                config.explorer.record = None
            self.refresh()


class ExploreOptions(LabelFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, 'Explore mode', **kwargs)
        self.enabled = tk.BooleanVar()
        self.vars = {key: tk.StringVar() for key, _, _ in SETTING_FIELDS}

        tk.Checkbutton(self, text='Explore mode: F4 walks the current map and attacks monsters '
                                  'instead of running a routine', variable=self.enabled).pack(
            side=tk.TOP, anchor=tk.W, padx=5, pady=(5, 0))
        grid = Frame(self)
        grid.pack(side=tk.TOP, anchor=tk.W, padx=5, pady=5)
        for i, (key, label, _) in enumerate(SETTING_FIELDS):
            r, c = divmod(i, 2)
            tk.Label(grid, text=label + ':').grid(row=r, column=c * 2, sticky=tk.E, padx=(8, 2), pady=2)
            tk.Entry(grid, textvariable=self.vars[key], width=8).grid(row=r, column=c * 2 + 1, sticky=tk.W)

        buttons = Frame(self)
        buttons.pack(side=tk.TOP, anchor=tk.W, padx=5, pady=(0, 5))
        tk.Button(buttons, text='Save settings', command=self.save).pack(side=tk.LEFT, padx=2)
        tk.Button(buttons, text='Capture my name tag', command=self.capture_tag).pack(side=tk.LEFT, padx=2)
        tk.Button(buttons, text='Test monster scan', command=self.test_scan).pack(side=tk.LEFT, padx=2)
        self.result = tk.StringVar()
        tk.Label(self, textvariable=self.result, fg='gray20', wraplength=700, justify=tk.LEFT).pack(
            side=tk.TOP, anchor=tk.W, padx=5, pady=(0, 5))
        self.after(500, self.load)

    def load(self):
        if config.explorer is None:
            return
        settings = config.explorer.settings
        self.enabled.set(bool(settings.get('enabled')))
        for key, _, _ in SETTING_FIELDS:
            self.vars[key].set(str(settings.get(key)))

    def save(self):
        if config.explorer is None:
            return
        settings = config.explorer.settings
        try:
            values = {key: cast(self.vars[key].get()) for key, _, cast in SETTING_FIELDS}
        except ValueError:
            messagebox.showerror('Explore settings', 'All settings must be numbers.')
            return
        settings.set('enabled', self.enabled.get())
        for key, value in values.items():
            settings.set(key, value)
        settings.save_config()
        self.result.set('Settings saved.')

    def capture_tag(self):
        if config.capture is None or config.capture.frame is None:
            messagebox.showinfo('Name tag', 'No game screen captured yet.')
            return
        frame = config.capture.frame.copy()

        def picked(region):
            x, y, w, h = region
            template = monsters.make_name_tag_template(frame[y:y + h, x:x + w])
            if template is None:
                messagebox.showerror('Name tag', 'No white name text found in that box.')
                return
            path = os.path.join(templates.ASSETS_DIR, 'classic', monsters.NAME_TAG_TEMPLATE)
            cv2.imwrite(path, template)
            templates.clear_cache()
            self.result.set(f'Saved your name tag ({template.shape[1]}x{template.shape[0]} px).')
        RegionPicker(self, frame, 'your name tag', picked)

    def test_scan(self):
        if config.explorer is None or config.capture is None or config.capture.frame is None:
            messagebox.showinfo('Monster scan', 'No game screen captured yet.')
            return
        details = {}
        targets = config.explorer.scan(details)
        player = details.get('found')
        where = f'Character found at {player}.' if player else \
            'Character name tag NOT found (use Capture my name tag).'
        if details.get('same_frame'):
            motion = 'The two screenshots were identical, so the screen capture is not updating.'
        elif details.get('blobs') is None:
            motion = (f"The whole screen changed ({details.get('ratio', 0):.0%}), "
                      'so it looked like the camera was moving.')
        else:
            boxes = details.get('boxes', [])
            motion = (f"{details.get('ratio', 0):.1%} of the screen changed; {len(boxes)} moving "
                      f"spot(s), {len(details['blobs'])} of monster size.")
        if targets:
            sides = ', '.join(f"{'left' if dx < 0 else 'right'} {abs(dx)} px" for dx, _, _ in targets[:5])
            found = f'{len(targets)} in range: {sides}.'
        else:
            found = 'Nothing in range.'
        folder = save_scan_debug(details, config.explorer.settings)
        self.result.set(f'{where} {motion} {found} Debug images: {folder}')


DEBUG_DIR = os.path.join('debug', 'monster_scan')


def save_scan_debug(details, settings):
    """Writes the two screenshots, the motion mask and an annotated overlay for checking."""

    os.makedirs(DEBUG_DIR, exist_ok=True)
    first, second = details.get('first'), details.get('second')
    if first is None or second is None:
        return DEBUG_DIR
    cv2.imwrite(os.path.join(DEBUG_DIR, 'first.png'), first)
    cv2.imwrite(os.path.join(DEBUG_DIR, 'second.png'), second)
    if details.get('mask') is not None:
        cv2.imwrite(os.path.join(DEBUG_DIR, 'mask.png'), details['mask'])

    overlay = second[:, :, :3].copy()
    px, py = details.get('player') or (0, 0)
    h_range, v_range = int(float(settings.get('h_range'))), int(float(settings.get('v_range')))
    min_area, max_area = int(settings.get('min_area')), int(settings.get('max_area'))
    # Blue: where an attack can reach
    cv2.rectangle(overlay, (px - h_range, py - v_range), (px + h_range, py + v_range), (255, 128, 0), 1)
    # Magenta: the character (green-ish if found from the name tag)
    colour = (0, 255, 0) if details.get('found') else (255, 0, 255)
    cv2.circle(overlay, (px, py), 6, colour, 2)
    # Every moving spot: yellow if too small/big, red if monster size
    for x, y, w, h, area in details.get('boxes', []):
        ok = min_area <= area <= max_area
        cv2.rectangle(overlay, (x, y), (x + w, y + h), (0, 0, 255) if ok else (0, 255, 255), 1)
        cv2.putText(overlay, str(area), (x, max(10, y - 2)), cv2.FONT_HERSHEY_SIMPLEX, 0.35,
                    (0, 0, 255) if ok else (0, 255, 255), 1)
    cv2.imwrite(os.path.join(DEBUG_DIR, 'overlay.png'), overlay)
    with open(os.path.join(DEBUG_DIR, 'summary.txt'), 'w') as f:
        f.write(f"player={details.get('player')} found={details.get('found')}\n")
        f.write(f"ratio={details.get('ratio')} attempts={details.get('attempts')} "
                f"same_frame={details.get('same_frame')}\n")
        f.write(f"boxes={details.get('boxes')}\n")
        f.write(f"targets={details.get('targets')}\n")
        f.write(f"frame_shape={second.shape}\n")
    return os.path.abspath(DEBUG_DIR)

