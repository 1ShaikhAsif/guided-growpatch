"""Check published PHerc0800 L0 slice coverage before running VC3D locally.

Bounds are inclusive scanner XYZ voxel indices, including any growth margin.
One extra slice on the high side is required for interpolation. No network I/O.
"""
import argparse
import json
from pathlib import Path


def check(root, low, high):
    meta = json.loads((root / 'metadata.json').read_text())
    for key, value in [('grid-step', 64), ('spiral-step', 20), ('input-level', 0),
                       ('sparse-volume', 1)]:
        if meta.get(key) != value:
            raise ValueError(f'Expected {key}={value}, got {meta.get(key)!r}')
    missing = []
    for plane, lo, hi in zip(('yz', 'xz', 'xy'), low, high):
        if lo < 0 or hi < lo:
            raise ValueError(f'Invalid {plane} slice interval {lo}..{hi}')
        count = 0
        for idx in range(lo, hi + 2):
            path = root / plane / f'{idx:06d}.grid'
            if not path.is_file() or not path.stat().st_size:
                missing.append(path)
            else:
                count += 1
        print(f'{plane} {lo:06d}..{hi+1:06d}  {count}/{hi-lo+2} nonempty')
    if missing:
        raise ValueError(f'{len(missing)} missing or empty slices, first {missing[0]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    for flag in ('--low', '--high'):
        parser.add_argument(flag, nargs=3, type=int, required=True, metavar=('X','Y','Z'))
    args = parser.parse_args()
    try:
        check(args.root, args.low, args.high)
    except (ValueError, OSError) as e:
        parser.error(str(e))
