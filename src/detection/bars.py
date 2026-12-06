"""
Reads how full the HP and MP bars are from a screenshot.

A bar is read inside a rectangle (x, y, width, height) given relative to the game
window. Bars fill from left to right, so the reading is the share of columns, counted
from the left edge, that contain the bar's colour. No Windows dependencies, so this
can be tested against saved screenshots.
"""

import cv2
import numpy as np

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


def read_hp(frame, region):
    return fill_fraction(frame, region, HP_RANGES)


def read_mp(frame, region):
    return fill_fraction(frame, region, MP_RANGES)
