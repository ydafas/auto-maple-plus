"""
Runs the bot's minimap and player detection on a saved screenshot, without the game.

    python tools/detect_screenshot.py assets/classic/screenshots/henesys.png

Writes <screenshot>_detected.png next to the input with the detected minimap outlined
in yellow and the player marked in red, and prints the player's relative position.
Use it to check new Classic templates and the border offsets in src/detection/minimap.py.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2  # noqa: E402

from src.detection import minimap  # noqa: E402


def main(path):
    frame = cv2.imread(path)
    if frame is None:
        print(f'Could not read {path}')
        return 2

    corners = minimap.find_minimap(frame)
    crop = minimap.crop_minimap(frame, corners)
    player = minimap.find_player(crop) if crop.size else None

    out = frame.copy()
    cv2.rectangle(out, corners[0], corners[1], (0, 255, 255), 1)
    print(f'Minimap: top-left {corners[0]}, bottom-right {corners[1]}')
    if player is None:
        print('Player dot: NOT FOUND')
    else:
        abs_xy = (corners[0][0] + player[0], corners[0][1] + player[1])
        cv2.circle(out, abs_xy, 4, (0, 0, 255), 1)
        rel = minimap.relative_position(player, crop)
        print(f'Player dot: {player} in minimap, relative position ({rel[0]:.3f}, {rel[1]:.3f})')

    root, _ = os.path.splitext(path)
    out_path = f'{root}_detected.png'
    cv2.imwrite(out_path, out)
    print(f'Saved {out_path}')
    return 0 if player is not None else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
