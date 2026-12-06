"""
Reads how full the HP and MP bars are from a screenshot.

A bar is read inside a rectangle (x, y, width, height) given relative to the game
window. If no rectangle is set, the bar is found automatically from the "HP"/"MP"
label drawn above it. Bars fill from left to right, so the reading is the share of columns, counted
from the left edge, that contain the bar's colour. No Windows dependencies, so this
can be tested against saved screenshots.
"""

import cv2
import numpy as np

from src.common import templates

# HSV colour ranges for the filled part of each bar (OpenCV hue is 0-179).
# Red wraps around hue 0, so HP has two ranges. Tune these from a Classic screenshot
# if a full bar does not read close to 100%.
HP_RANGES = (
    ((0, 120, 120), (10, 255, 255)),
    ((170, 120, 120), (179, 255, 255)),
)
MP_RANGES = (
    ((95, 120, 120), (130, 255, 255)),
)

# A column counts as filled when at least this share of its pixels match the colour
COLUMN_FILL_RATIO = 0.3


# Classic World draws an "HP" and an "MP" label above each bar. When no region is set
# by hand, the bars are found from these labels: (dx, dy, width, height) of the bar's
# inside, measured from the label template's top-left corner.
LABEL_TO_BAR = {'hp': (2, 16, 105, 14), 'mp': (2, 16, 105, 14)}
LABEL_TEMPLATES = {'hp': 'hp_label.png', 'mp': 'mp_label.png'}
LABEL_MATCH_THRESHOLD = 0.8


def locate(frame, bar):
    """
    Finds BAR ('hp' or 'mp') from its on-screen label.
    :return:    (x, y, width, height) of the bar inside FRAME, or None if not found.
    """

    template = templates.load(LABEL_TEMPLATES[bar])
    if frame is None or template is None:
        return None
    # The status bar is at the bottom: only search the lower third of the window
    top = frame.shape[0] * 2 // 3
    lower = frame[top:]
    gray = lower if lower.ndim == 2 else cv2.cvtColor(np.ascontiguousarray(lower[:, :, :3]),
                                                       cv2.COLOR_BGR2GRAY)
    if gray.shape[0] < template.shape[0] or gray.shape[1] < template.shape[1]:
        return None
    result = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(result)
    if score < LABEL_MATCH_THRESHOLD:
        return None
    dx, dy, w, h = LABEL_TO_BAR[bar]
    return [x + dx, top + y + dy, w, h]


def resolve_region(frame, bar, region):
    """Returns REGION if it was set by hand, otherwise the label-located region."""

    return region if valid_region(region) else locate(frame, bar)


def valid_region(region):
    return region is not None and len(region) == 4 and region[2] > 0 and region[3] > 0


def crop(frame, region):
    x, y, w, h = (int(v) for v in region)
    return frame[max(0, y):y + h, max(0, x):x + w]


def color_mask(image, ranges):
    """Returns a boolean mask of the pixels in IMAGE that fall in any of the HSV RANGES."""

    if image.ndim == 2:
        raise ValueError('Bar reading needs a colour image, not grayscale')
    bgr = image[:, :, :3]
    hsv = cv2.cvtColor(np.ascontiguousarray(bgr), cv2.COLOR_BGR2HSV)
    mask = np.zeros(hsv.shape[:2], dtype=bool)
    for low, high in ranges:
        mask |= cv2.inRange(hsv, np.array(low), np.array(high)) > 0
    return mask


def fill_fraction(frame, region, ranges, column_ratio=COLUMN_FILL_RATIO):
    """
    Measures how full a bar is.
    :param frame:   BGR or BGRA screenshot of the game window.
    :param region:  (x, y, width, height) of the bar inside FRAME.
    :param ranges:  HSV ranges of the bar's filled colour.
    :return:        A float from 0.0 to 1.0, or None if the region is not set or empty.
    """

    if frame is None or not valid_region(region):
        return None
    area = crop(frame, region)
    if area.size == 0:
        return None
    filled_columns = color_mask(area, ranges).mean(axis=0) >= column_ratio
    if not filled_columns.any():
        return 0.0
    # The bar fills from the left: use the right-most filled column, ignoring isolated
    # specks of matching colour far to the right of the filled part.
    width = filled_columns.size
    filled = np.flatnonzero(filled_columns)
    gaps = np.diff(filled)
    if gaps.size and gaps.max() > max(3, width // 20):
        filled = filled[:np.argmax(gaps > max(3, width // 20)) + 1]
    return float(filled[-1] + 1) / width


def read_hp(frame, region=None):
    """HP fill (0-1). REGION may be omitted or empty to find the bar automatically."""

    return fill_fraction(frame, resolve_region(frame, 'hp', region), HP_RANGES)


def read_mp(frame, region=None):
    """MP fill (0-1). REGION may be omitted or empty to find the bar automatically."""

    return fill_fraction(frame, resolve_region(frame, 'mp', region), MP_RANGES)
