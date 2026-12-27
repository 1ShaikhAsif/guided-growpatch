"""Cut parts of a surface that side views (side_view.py) show leaving the sheet, and keep the piece around a seed.
  cut_by_eye.py SRC OUT --seed z y x [--seams] --cut "r>=143" "(r<24)&(c<28)"     r = grid row, c = grid column
  --seams also cuts sudden tilts (seams.py)"""
import argparse, os, re, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parent)); os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g, guided as G; from seams import seams
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("src", type=Path); a.add_argument("out", type=Path)
a.add_argument("--seed", type=float, nargs=3, required=True, metavar=("Z", "Y", "X")); a.add_argument("--seams", action="store_true"); a.add_argument("--cut", nargs="+", default=[]); a = a.parse_args()
p, ok = g.load_mesh(a.src); k = ok.copy(); r, c = np.mgrid[:ok.shape[0], :ok.shape[1]]
if a.seams: k &= ~seams(p, ok)
for e in a.cut:
    if not re.fullmatch(r"[rc0-9<>=&|() ]+", e): sys.exit(f"only r, c, numbers and < > = & | ( ) are allowed: {e}")
    k &= ~eval(e, {"__builtins__": {}}, {"r": r, "c": c})
lab, _ = ndi.label(k); d = np.where(k, np.linalg.norm(p - a.seed, axis=-1), 1e9); k = lab == lab[np.unravel_index(d.argmin(), d.shape)]; mm = (g.STEP * g.UM / 1000) ** 2
G.save_mesh(a.out, p, k, np.full(k.shape, 10)); print(f"{ok.sum()} -> {k.sum()} cells, {k.sum()*mm:.0f} mm2")
