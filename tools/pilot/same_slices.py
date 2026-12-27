"""Two surfaces drawn in the same flat CT slices (constant z), for a before/after picture. Heights are fixed: a quarter, half and three quarters of the
height both surfaces cover. Only the needed plane of each CT piece is read (range requests), nothing is saved except the picture data.
  VC_SCROLL=PHerc0813 same_slices.py BEFORE AFTER out.npz"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grow_region as g
C = 128
def plane(z, y0, y1, x0, x1):
    """CT at height z. Pieces are stored uncompressed, so one 128 x 128 plane is a 16 kB range."""
    out = np.zeros((y1 - y0, x1 - x0), np.uint8); zi, off = z // C, (z % C) * C * C
    def one(yx):
        for t in range(5):
            try:
                with urlopen(Request(f"{g.BUCKET}{g.CT}0/{zi}/{yx[0]}/{yx[1]}", headers={"Range": f"bytes={off}-{off + C * C - 1}"}), timeout=60) as r:
                    b = r.read(C * C + 1); assert r.status == 206 and len(b) == C * C; return yx, np.frombuffer(b, np.uint8).reshape(C, C)
            except HTTPError as e:
                if e.code == 404: return yx, None
                if t == 4: raise
            except OSError:
                if t == 4: raise
    with ThreadPoolExecutor(12) as pool:
        for (i, j), a in pool.map(one, [(i, j) for i in range(y0 // C, (y1 - 1) // C + 1) for j in range(x0 // C, (x1 - 1) // C + 1)]):
            if a is None: continue
            ya, yb, xa, xb = max(i * C, y0), min(i * C + C, y1), max(j * C, x0), min(j * C + C, x1); out[ya - y0:yb - y0, xa - x0:xb - x0] = a[ya - i * C:yb - i * C, xa - j * C:xb - j * C]
    return out
def cut(p, ok, z):
    """Line pieces (y, x, y, x) where the mesh crosses height z: every mesh cell is two triangles."""
    seg = []; v = [p[:-1, :-1], p[:-1, 1:], p[1:, :-1], p[1:, 1:]]; full = ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, :-1] & ok[1:, 1:]
    for tri in ((0, 1, 2), (1, 3, 2)):
        t = np.stack([v[k][full] for k in tri], 1); s = t[..., 0] > z; t, s = t[s.any(1) & ~s.all(1)], s[s.any(1) & ~s.all(1)]; ends = []
        lone = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1)); r = np.arange(len(t))
        for k in (1, 2):
            a, b = t[r, lone], t[r, (lone + k) % 3]; f = (z - a[:, 0]) / (b[:, 0] - a[:, 0]); ends.append((a + f[:, None] * (b - a))[:, 1:])
        seg.append(np.concatenate(ends, 1))
    return np.concatenate(seg)
if __name__ == "__main__":
    A, B = (g.load_mesh(Path(m)) for m in sys.argv[1:3]); za, zb = (m[0][m[1]][:, 0] for m in (A, B)); lo, hi = max(za.min(), zb.min()), min(za.max(), zb.max()); res = {}
    for f in (.25, .5, .75):
        z = int(round(lo + f * (hi - lo))); a, b = cut(*A, z), cut(*B, z); q = np.concatenate([a, b]).reshape(-1, 2); y0, x0 = np.floor(q.min(0)).astype(int) - 60; y1, x1 = np.ceil(q.max(0)).astype(int) + 60
        res[f"ct_{z}"], res[f"before_{z}"], res[f"after_{z}"], res[f"at_{z}"] = plane(z, y0, y1, x0, x1), a, b, np.array([y0, x0]); print(z, (y0, y1, x0, x1), "before", len(a), "after", len(b), flush=True)
    np.savez_compressed(sys.argv[3], **res)
