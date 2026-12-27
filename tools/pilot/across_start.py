"""Starting surface on the sheet across an open gap: the measured opposite face, smoothed, moved onto M7, cut to what passes the sheet check.
  across_start.py GRID.npz GAP.npz META OUT_MESH      (GRID.npz and META as for gap_map.py)"""
import os, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parent)); os.environ.setdefault("VC_SCROLL", "PHerc0813")
import grow_region as g, guided as G, sheet_check as sc, rounds as R; from side_view import Stream
if len(sys.argv) != 5: sys.exit(__doc__)
name, gap, meta, out = sys.argv[1], np.load(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
f = np.load(name); p, ok = f["mesh"].astype(float), f["ok"]
n = g.normals(np.where(ok[..., None], p, np.nan)); far = gap["far"]; face = gap["use"] & np.isfinite(far) & np.isfinite(n).all(-1); w = far - gap["near"]; face &= w >= 6
m7 = Stream(g.M7, meta / "m7", keep=60)
med = lambda a, m, s: ndi.generic_filter(np.where(m, a, np.nan), lambda v: np.nanmedian(v) if np.isfinite(v).sum() >= s * s / 2 else np.nan, size=s)
import warnings; warnings.simplefilter("ignore")
e = med(far, face, 3); use = np.isfinite(e)
# depth of the M7 sheet just behind the face: centre of the first M7 run between 3 voxels before and 12 behind it
K = np.arange(-3, 13); prof = np.zeros(e.shape + (len(K),), bool); I = np.argwhere(use)
for s in range(0, len(I), 1500):
    q = I[s:s + 1500]; y, x = q.T; pts = p[y, x][:, None] + (e[y, x][:, None] + K)[..., None] * n[y, x][:, None]; prof[y, x] = (m7.sample(pts.reshape(-1, 3), 8, order=0) >= 51).reshape(len(q), -1)
d = np.full(e.shape, np.nan)
for y, x in I:
    r = np.flatnonzero(prof[y, x])
    if len(r): stop = np.flatnonzero(np.diff(r) > 1); r = r[:stop[0] + 1] if len(stop) else r; d[y, x] = K[r].mean()
print("face cells", use.sum(), "with M7 behind it %.2f" % np.isfinite(d)[use].mean(), "depth of M7 behind the face: median %.1f, quartiles %s" % (np.nanmedian(d), np.nanpercentile(d, (25, 75))))
z = med(e + d, np.isfinite(e + d), 5)
# second pass: a smooth sheet through the good cells (small holes bridged), then the M7 run nearest to it
def smooth(z, s, reach): m = np.isfinite(z) & np.isfinite(n).all(-1); u = ndi.gaussian_filter(np.where(m, z, 0.), s) / np.maximum(ndi.gaussian_filter(m.astype(float), s), 1e-6); return np.where((ndi.distance_transform_edt(~m) <= reach) & np.isfinite(n).all(-1), u, np.nan)
for s_, tol in ((2.5, 6), (1.5, 4)):
    z0 = smooth(z, s_, 4); K = np.arange(-8, 9); I = np.argwhere(np.isfinite(z0)); z = np.full(e.shape, np.nan)
    for s in range(0, len(I), 1500):
        q = I[s:s + 1500]; y, x = q.T; hit = (m7.sample((p[y, x][:, None] + (z0[y, x][:, None] + K)[..., None] * n[y, x][:, None]).reshape(-1, 3), 8, order=0) >= 51).reshape(len(q), -1)
        for (yy, xx), h in zip(q, hit):
            lab, m = ndi.label(h)
            if m: c = np.array(ndi.mean(K, lab, range(1, m + 1))); c = c[abs(c).argmin()]; z[yy, xx] = z0[yy, xx] + c if abs(c) <= tol else np.nan
z = smooth(z, .8, 2); have = np.isfinite(z) & np.isfinite(n).all(-1); q = np.where(have[..., None], p + np.nan_to_num(z)[..., None] * n, 0)
np.savez_compressed(out.parent / (out.name + "-raw.npz"), q=q, have=have, z=z, d=d, e=e)
sup, _, _ = sc.support(q, have, m7); bad = sc.lengths(q, have) | sc.overlaps(q, have)
L = [np.linalg.norm(np.diff(q, axis=a), axis=-1)[(have[1:] & have[:-1]) if a == 0 else (have[:, 1:] & have[:, :-1])] for a in (0, 1)]
print("spacing (nominal 20): down %s along %s" % tuple(np.percentile(l, (5, 50, 95)).round(1) for l in L), "bad cells", int((bad & have).sum()))
D = med(z - e, np.isfinite(z - e), 3); wrong = ~(np.nan_to_num(D, nan=99) <= 11.5) | ~(np.nan_to_num(D, nan=-99) >= -1.5); bad = bad | wrong   # much deeper than the face = the next sheet down
good = have & (np.nan_to_num(sup) >= .55) & ~bad; frac = ndi.uniform_filter(good.astype(float), 9); lab, m = ndi.label(ndi.binary_opening(good, iterations=2)); big = 1 + np.argmax(ndi.sum(np.ones_like(sup), lab, range(1, m + 1)))
seed = np.unravel_index(np.where(lab == big, ndi.distance_transform_edt(np.pad(lab == big, 1))[1:-1, 1:-1], -1).argmax(), lab.shape)
k = sc.keep(sup, have, seed, bad=bad); mm = .0350606
print("supported %.0f%%" % (100 * np.mean(sup[have] >= .55)), "kept %d cells = %.0f mm2" % (k.sum(), k.sum() * mm), "best 15 mm square %.0f%%" % (100 * R.square(k)), "seed cell", seed, "SEED z,y,x =", ",".join(f"{v:.0f}" for v in q[seed]))
i, j = np.nonzero(k); s = np.s_[i.min():i.max() + 1, j.min():j.max() + 1]; G.save_mesh(out, q[s], k[s], np.full(k[s].shape, 10)); print("grid", k[s].shape, "rows", i.min(), i.max(), "cols", j.min(), j.max(), "box xyz", q[k].min(0)[::-1].round(), q[k].max(0)[::-1].round(), f"{m7.bytes/1e6:.0f} MB")
