"""Side view of the CT along lines of a mesh: across = along the surface, down = depth along the normal. A surface that stays on its sheet has a flat
bright line at depth 0. CT pieces are read into memory only.
  VC_SCROLL=PHerc0813 side_view.py MESH out.npz --rows 74 --cols 74 --meta META [--half 60]
META is a folder for two small description files."""
import argparse, sys, time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
import numpy as np
from scipy.ndimage import map_coordinates
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grow_region as g


class Stream(g.Volume):
    """Same sampling as grow_region.Volume, but chunks stay in memory (a few at a time) and never touch the disk."""
    def __init__(self, key, root, keep=120):
        super().__init__(key, root); self.mem, self.keep, self.bytes = OrderedDict(), keep, 0
    def get(self, i):
        for attempt in range(6):
            try:
                with urlopen(g.BUCKET + self.key + "0/" + self.sep.join(map(str, i)), timeout=60) as r: return i, r.read()
            except HTTPError as e:
                if e.code == 404: return i, None
                if e.code < 500: raise
            except OSError: pass
            time.sleep(2 ** attempt)
        raise OSError(f"chunk {i} failed")
    def ready(self, ids, workers):
        for i in ids:  # chunks needed now must not be the next ones dropped
            if i in self.mem: self.mem.move_to_end(i)
        with ThreadPoolExecutor(workers) as pool:
            for i, raw in pool.map(self.get, [i for i in ids if i not in self.mem]):
                self.mem[i] = raw; self.bytes += len(raw or b"")
        while len(self.mem) > max(self.keep, len(ids)): self.mem.popitem(last=False)
    def chunk_array(self, i):
        raw = self.mem.get(i)
        return None if raw is None else np.frombuffer(self.codec.decode(raw) if self.codec else raw, np.uint8).reshape(self.chunk)


def line(p, n, ok, axis, k):
    """Points and normals every voxel along mesh row (axis 0) or column (axis 1) k."""
    q, m, v = (p[k], n[k], ok[k]) if axis == 0 else (p[:, k], n[:, k], ok[:, k])
    t = np.arange(0, len(q) - 1, 1 / g.STEP); i = t.astype(int); f = (t - i)[:, None]
    good = v[i] & v[i + 1] & np.isfinite(m[i]).all(1) & np.isfinite(m[i + 1]).all(1)
    d = m[i] * (1 - f) + m[i + 1] * f
    return q[i] * (1 - f) + q[i + 1] * f, d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9), good


def view(p, n, ok, axis, k, vols, half, workers=16):
    pts, d, good = line(p, n, ok, axis, k); z = np.arange(-half, half + 1); out = []
    for vol in vols:
        a = np.zeros((len(z), len(pts)), np.float32)
        for s in range(0, len(pts), 400):  # keeps memory bounded
            e = np.flatnonzero(good[s:s + 400]) + s
            if len(e): a[:, e] = vol.sample((pts[e][None] + z[:, None, None] * d[e][None]).reshape(-1, 3), workers).reshape(len(z), -1)
        out.append(a)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("mesh", type=Path); ap.add_argument("out"); ap.add_argument("--rows", type=int, nargs="*", default=[])
    ap.add_argument("--cols", type=int, nargs="*", default=[]); ap.add_argument("--half", type=int, default=60); ap.add_argument("--meta", type=Path, required=True)
    a = ap.parse_args()
    p, ok = g.load_mesh(a.mesh); n = g.normals(np.where(ok[..., None], p, np.nan))
    ct, m7 = Stream(g.CT, a.meta / "ct"), Stream(g.M7, a.meta / "m7"); print("mesh", p.shape, "chunks", ct.chunk, m7.chunk, flush=True)
    res = {}
    for axis, ks in ((0, a.rows), (1, a.cols)):
        for k in ks:
            t = time.time(); c, m = view(p, n, ok, axis, k, (ct, m7), a.half); name = f"{'row' if axis == 0 else 'col'}{k}"
            res["ct_" + name], res["m7_" + name] = np.rint(c).astype(np.uint8), np.rint(m).astype(np.uint8)
            print(name, c.shape, f"{time.time()-t:.0f} s, {(ct.bytes+m7.bytes)/1e6:.0f} MB so far", flush=True)
    np.savez_compressed(a.out, **res)
