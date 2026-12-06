"""
Lists every image template the bot uses for the active features and where it loads from.

    classic   - found in assets/classic/ (captured from Classic World)
    fallback  - only the old modern-GMS template in assets/ exists (may not match Classic)
    missing   - not found at all

Run from the repo root:  python tools/check_templates.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.common import classic, templates  # noqa: E402


def main():
    rows = templates.report()
    width = max(len(name) for name, _, _ in rows)
    counts = {'classic': 0, 'fallback': 0, 'missing': 0}
    print(f'Profile: {classic.PROFILE}   (templates load from assets/{classic.PROFILE}/ first)\n')
    for name, status, description in sorted(rows, key=lambda r: (r[1] != 'missing', r[1], r[0])):
        counts[status] += 1
        print(f'  {status:<8}  {name:<{width}}  {description}')
    print(f"\n{counts['classic']} classic, {counts['fallback']} fallback, {counts['missing']} missing")
    if counts['fallback'] or counts['missing']:
        print('Capture the fallback/missing ones from Classic World into '
              f'assets/{classic.PROFILE}/ (see assets/classic/README.md).')
    return 1 if counts['missing'] else 0


if __name__ == '__main__':
    sys.exit(main())
