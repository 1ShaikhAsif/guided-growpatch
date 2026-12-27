"""Width of the open gap on the outer side of a traced sheet, and where the next sheet's face lies. CT pieces stay in memory.
  gap_map.py GRID.npz META OUT.npz
GRID.npz holds mesh (rows, columns, zyx), ok and trusted; its normals must point into the gap. META is a folder for a small description file."""
import os, sys, time
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parent)); os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g; from side_view import Stream
if len(sys.argv) != 4: sys.exit(__doc__)
name, meta, out = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
f = np.load(name); p, ok, tr = f["mesh"].astype(float), f["ok"], f["trusted"]
n = g.normals(np.where(ok[..., None], p, np.nan)); use = tr & np.isfinite(n).all(-1); ct = Stream(g.CT, meta / "ct", keep=60)
Z = np.arange(-8, 100); prof = np.zeros(tr.shape + (len(Z),), np.uint8); t = time.time(); B = 10
for r in range(0, tr.shape[0], B):
    for c in range(0, tr.shape[1], B):
        q = np.argwhere(use[r:r + B, c:c + B]) + [r, c]
        if not len(q): continue
        P, N = p[q[:, 0], q[:, 1]], n[q[:, 0], q[:, 1]]; a = np.cross(N, [1., 0, 0]); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(N, a)
        off = [(0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)]   # small average so single specks do not count as papyrus
        base = np.mean([ct.sample((P[:, None] + Z[None, :, None] * N[:, None] + (i * a + j * b)[:, None]).reshape(-1, 3), 16).reshape(len(q), -1) for i, j in off], 0)
        prof[q[:, 0], q[:, 1]] = np.rint(base)
    print(r, f"{time.time()-t:.0f} s {ct.bytes/1e6:.0f} MB", flush=True)
solid = ndi.uniform_filter1d(prof.astype(np.float32), 3, axis=-1) > 72
near = np.full(tr.shape, np.nan); far = near.copy()
for y, x in np.argwhere(use):
    s = solid[y, x]; k = 8 + 14
    e = next((i for i in range(2, k) if s[i] and not s[i + 1:i + 6].any()), None)      # last papyrus before at least 5 empty voxels
    if e is None: continue
    w = next((i for i in range(e + 6, len(s) - 1) if s[i] and s[i + 1]), None); near[y, x] = Z[e]; far[y, x] = Z[w] if w else np.inf
np.savez_compressed(out, prof=prof, near=near, far=far, use=use)
