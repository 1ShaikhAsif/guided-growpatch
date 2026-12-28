"""The CT along a finished surface, laid out flat, so that the papyrus fibres can be seen. Also saves which part the automatic check accepts.
Depths are voxels inward from the mesh (the m7 surface follows the back of the sheet; the written face is about 7 voxels in). Their mean is the picture.
CT pieces are read into memory only.
  surface_view.py MESH out.npz --seed z y x [--depths 5 6 7 8 9] [--px 10] [--stack]"""
import argparse, os, sys, time
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H.parent / "bench")]; os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g, sheet_check as sc; from m7mem import Vol
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("mesh", type=Path); ap.add_argument("out")
ap.add_argument("--seed", type=float, nargs=3, required=True, metavar=("Z", "Y", "X")); ap.add_argument("--depths", type=float, nargs="+", default=[5, 6, 7, 8, 9])
ap.add_argument("--px", type=int, default=10, help="pixels per grid cell of 20 voxels"); ap.add_argument("--stack", action="store_true", help="keep every depth"); ap.add_argument("--rows", type=int, nargs=2); ap.add_argument("--cols", type=int, nargs=2)
a = ap.parse_args(); p, ok = g.load_mesh(a.mesh); n = g.normals(np.where(ok[..., None], p, np.nan)); use = ok & np.isfinite(n).all(-1); K = a.px
full = use[:-1, :-1] & use[1:, :-1] & use[:-1, 1:] & use[1:, 1:]
if a.rows: full[:a.rows[0]] = full[a.rows[1]:] = False
if a.cols: full[:, :a.cols[0]] = full[:, a.cols[1]:] = False
r, c = np.nonzero(full); f = (np.arange(K) + .5) / K; v, u = (q.ravel() for q in np.meshgrid(f, f, indexing="ij")); W = np.stack([(1 - v) * (1 - u), v * (1 - u), (1 - v) * u, v * u], 1)
corner = lambda q: np.stack([q[r + i, c + j] for i, j in ((0, 0), (1, 0), (0, 1), (1, 1))], 1)
P, N = corner(p), corner(n); block = P.mean(1).astype(int) // 128; order = np.lexsort(block.T[::-1]); cuts = np.flatnonzero((np.diff(block[order], axis=0) != 0).any(1)) + 1
ct = Vol(g.BUCKET + g.CT, keep=60, workers=12); D = np.array(a.depths); img = np.zeros((len(D) if a.stack else 1, full.shape[0] * K, full.shape[1] * K), np.uint8); t = time.time(); groups = np.split(order, cuts)
for m, q in enumerate(groups):
    b, d = np.einsum("kc,ncd->nkd", W, P[q]), np.einsum("kc,ncd->nkd", W, N[q]); d /= np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
    s = ct.sample((b[None] - D[:, None, None, None] * d[None]).reshape(-1, 3)).reshape(len(D), len(q), K, K)
    if not a.stack: s = s.mean(0, keepdims=True)
    for j, i in enumerate(q): img[:, r[i] * K:r[i] * K + K, c[i] * K:c[i] * K + K] = np.rint(s[:, j])
    if m % 100 == 0: print(f"{m} of {len(groups)} blocks, {time.time() - t:.0f} s", flush=True)
sup, _, _ = sc.support(p, ok, Vol(g.BUCKET + g.M7, keep=120, workers=12)); at = np.unravel_index(np.where(ok, np.linalg.norm(p - a.seed, axis=-1), 1e9).argmin(), ok.shape)
good = sc.keep(sup, ok, at, bad=sc.lengths(p, ok) | ndi.binary_dilation(sc.overlaps(p, ok), iterations=2)); mm = (g.STEP * g.UM / 1000) ** 2
print(f"on one sheet: {good.sum() * mm:.0f} of {ok.sum() * mm:.0f} mm2; seed at grid {at}"); np.savez_compressed(a.out, img=img, ok=ok, good=good, seed=np.array(at), depths=D, px=K)
