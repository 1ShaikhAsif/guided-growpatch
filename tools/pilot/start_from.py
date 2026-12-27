"""First step: keep the part of a finished GrowPatch surface that passes the sheet check, as the start for guided rounds.
The surface map is read in memory; nothing but the result is saved.
  VC_SCROLL=PHerc0813 SEED=z,y,x start_from.py SRC META OUT x0 y0 z0 x1 y1 z1     (META: folder for two small description files)"""
import os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent)); os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g, guided as G, rounds as R; from side_view import Stream
if len(sys.argv) != 10: sys.exit(__doc__)
src, meta, out, v = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), list(map(int, sys.argv[4:10]))
p, ok, sup, bad, k = R.judge(src, Stream(g.M7, meta / "m7", keep=250), [v[:3], v[3:]]); mm = (g.STEP * g.UM / 1000) ** 2
i, j = np.nonzero(k); s = np.s_[i.min():i.max() + 1, j.min():j.max() + 1]; G.save_mesh(out, p[s], k[s], np.full(k[s].shape, 10))
print(f"{ok.sum()} cells = {ok.sum()*mm:.0f} mm2 grown, {k.sum()} cells = {k.sum()*mm:.0f} mm2 kept, best 15 mm square {R.square(k):.0%}")
