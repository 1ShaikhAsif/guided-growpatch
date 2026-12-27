"""How much of a finished surface stays on one sheet, by the automatic check run fresh on every link. Gives the numbers in the README's first table.
  VC_SCROLL=PHerc0813 check_surface.py MESH META --seed z y x        (META: folder for two small description files)"""
import argparse, os, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parent)); os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g, rounds as R, sheet_check as sc; from seams import seams; from side_view import Stream
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("mesh", type=Path); a.add_argument("meta", type=Path); a.add_argument("--seed", type=float, nargs=3, required=True, metavar=("Z", "Y", "X")); a = a.parse_args()
p, ok = g.load_mesh(a.mesh); sup, _, _ = sc.support(p, ok, Stream(g.M7, a.meta / "m7", keep=250)); mm = (g.STEP * g.UM / 1000) ** 2
at = np.unravel_index(np.where(ok, np.linalg.norm(p - a.seed, axis=-1), 1e9).argmin(), ok.shape); bad = sc.lengths(p, ok) | ndi.binary_dilation(sc.overlaps(p, ok), iterations=2)
print(f"surface: {ok.sum()} cells, {ok.sum()*mm:.0f} mm2")
for name, b in (("without the tilt check", bad), ("with the tilt check", bad | seams(p, ok))): k = sc.keep(sup, ok, at, bad=b); print(f"on one sheet, {name}: {k.sum()} cells, {k.sum()*mm:.0f} mm2, best 15 mm square {R.square(k):.0%}")
