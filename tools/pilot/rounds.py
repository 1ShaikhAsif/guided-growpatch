"""Round-by-round guided tracing on a Linux machine with 4 cores. Each round grows with four settings side by side, cuts what leaves the sheet and keeps the best.
  rounds.py prepare WORK x0 y0 z0 x1 y1 z1        copy M7 and direction maps for a box
  rounds.py control WORK SRC                      cut a known-good patch, regrow it, compare
  rounds.py grow WORK SRC NAME ROUNDS ADD [corr.json]
Needs VC_GROW (path of vc_grow_seg_from_seed), VC_SCROLL and SEED (z,y,x of a point surely on the sheet).
EXTRA='{"growth_directions":["up","left"]}' passes extra settings to the tracer."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import grow_region as g, guided as G, sheet_check as sc
from seams import seams
SEED = np.array(list(map(float, os.environ.get("SEED", "10500,4356,5544").split(","))))   # z, y, x; the default is the original seed of big-o4
SETTINGS = [("a", {}), ("b", dict(straight_weight=.05)), ("c", dict(snap_weight=.4)), ("d", dict(straight_weight=.05, snap_weight=.4, dist_weight=.6))][:int(os.environ.get("N_SETTINGS", 4))]


def prepare(work, lo, hi):
    m7 = g.Volume(g.M7, work / "m7.zarr"); m7.ready(m7.box_ids(np.array(lo[::-1]), np.array(hi[::-1]) + 1), 48); grids = work / "grids"
    g.fetch(g.GRIDS + "metadata.json", grids / "metadata.json")
    g.fetch_all([(g.GRIDS + f"{d}/{i:06d}.grid", grids / d / f"{i:06d}.grid") for d, a, b in zip(("yz", "xz", "xy"), lo, hi) for i in range(a, b + 2)], 48)
    (work / "box.json").write_text(json.dumps([lo, hi]))


def judge(mesh, m7, box, margin=380, old=None):
    """Points of a grown mesh that stay on the sheet. Growing also moves points near the edge; a point kept earlier goes back to its old place when its new one fails."""
    p, ok = g.load_mesh(mesh); lo, hi = (np.array(b[::-1], float) for b in box); ok &= ((p > lo + margin) & (p < hi - margin)).all(-1)
    flaws = lambda p, ok: sc.lengths(p, ok) | seams(p, ok) | ndi.binary_dilation(sc.overlaps(p, ok), iterations=2)
    at = lambda ok, p: np.unravel_index(np.where(ok, np.linalg.norm(p - SEED, axis=-1), 1e9).argmin(), ok.shape)
    if old is None: sup, _, _ = sc.support(p, ok, m7); bad = flaws(p, ok); return p, ok, sup, bad, sc.keep(sup, ok, at(ok, p), bad=bad)
    q, o = g.load_mesh(old); x, y = json.loads((mesh / "meta.json").read_text())["grid_offset"]; x, y = int(round(x)), int(round(y)); s = np.s_[y:y+q.shape[0], x:x+q.shape[1]]
    was = np.zeros(ok.shape, bool); was[s] = o; P = np.zeros_like(p); P[s] = q; fixed = was & ok & (np.linalg.norm(p - P, axis=-1) < .5)
    if fixed.sum() < .2 * o.sum(): print("    note: only", fixed.sum(), "of", o.sum(), "earlier points are unmoved", flush=True)
    sup, _, _ = sc.support(p, ok, m7, ~fixed); bad = flaws(p, ok); k = sc.keep(sup, ok, at(ok, p), bad=bad)
    back = was & ~k; p = np.where(back[..., None], P, p); ok = k | was; same = was & (np.linalg.norm(p - P, axis=-1) < .5)
    sup, _, _ = sc.support(p, ok, m7, ~same); bad = flaws(p, ok); sup[was], bad[was] = 1, False; return p, ok, sup, bad, sc.keep(sup, ok, at(was, p), bad=bad) | was


def square(k, n=80):
    """Best share of a 15 x 15 mm square that is kept."""
    if min(k.shape) < n: k = np.pad(k, n // 2)
    s = np.pad(k.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0))); return float((s[n:, n:] - s[:-n, n:] - s[n:, :-n] + s[:-n, :-n]).max() / n ** 2)


def one_round(src, base, work, m7, box, add, corr, r):
    def run(s):
        dst = base / f"r{r}{s[0]}"
        try: G.resume(src, dst, work / "m7.zarr", work / "grids", add, corr=corr, threads=1, timeout=900, rng=7 + r, **s[1], **json.loads(os.environ.get("EXTRA", "{}"))); return s[0], (dst, *judge(dst, m7, box, old=src))
        except Exception as e: print("   ", s[0], "failed:", repr(e)[:200], flush=True); return s[0], None
    with ThreadPoolExecutor(4) as pool: res = [(n, v) for n, v in pool.map(run, SETTINGS) if v]
    if not res: return None
    print("   ", " ".join(f"{n}: grown {v[2].sum()} kept {v[5].sum()}" for n, v in res), flush=True); return max(res, key=lambda t: t[1][5].sum())


def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    cmd, work = sys.argv[1], Path(sys.argv[2]).resolve()
    if cmd == "prepare": v = list(map(int, sys.argv[3:9])); return prepare(work, v[:3], v[3:])
    m7, box, src = g.Volume(g.M7, work / "m7.zarr"), json.loads((work / "box.json").read_text()), Path(sys.argv[3]).resolve()
    if cmd == "control":
        from scipy.spatial import cKDTree
        p, ok = g.load_mesh(src); r, c = np.nonzero(ok); d = np.where(ok, np.linalg.norm(p - SEED, axis=-1), 1e9); a, b = np.unravel_index(d.argmin(), d.shape); cut = ok.copy(); cut[:, b - 12:] &= False; cut[:, :b - 45] = False
        cut[a + 3:] = False; cut[:a - 40] = False; G.save_mesh(work / "control-src", p, cut, np.full(ok.shape, 10)); f = np.linspace(0, 1, 8, endpoint=False)
        full = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]; P = [q[full] for q in (p[:-1, :-1], p[1:, :-1], p[:-1, 1:], p[1:, 1:])]
        T = cKDTree(np.concatenate([P[0]*(1-u)*(1-v) + P[1]*u*(1-v) + P[2]*(1-u)*v + P[3]*u*v for u in f for v in f])); old = cKDTree(p[cut])
        def run(s):
            dst = work / f"control-{s[0]}"; G.resume(work / "control-src", dst, work / "m7.zarr", work / "grids", 15, threads=1, timeout=600, **s[1]); q, k = g.load_mesh(dst); new = k & (np.nan_to_num(old.query(np.where(k[..., None], q, 0))[0]) > 15)
            e = T.query(q[new])[0]; lim = e < 60; return f"{s[0]}: {new.sum()} new cells; of those near the known area ({lim.sum()}): within 3 voxels {np.mean(e[lim] < 3):.0%}, median {np.median(e[lim]):.1f}"
        with ThreadPoolExecutor(4) as pool: print("\n".join(pool.map(run, SETTINGS))); return
    base = work / sys.argv[4]; base.mkdir(exist_ok=True); rounds, add = int(sys.argv[5]), int(sys.argv[6]); corr = Path(sys.argv[7]).resolve() if len(sys.argv) > 7 else None; last = 0
    for r in range(rounds):
        t = time.time(); best = one_round(src, base, work, m7, box, add, corr, r); corr = None
        if best is None: break
        n, (dst, p, ok, sup, bad, k) = best; i, j = np.nonzero(k); s = np.s_[i.min():i.max()+1, j.min():j.max()+1]; src = base / f"keep{r}"
        G.save_mesh(src, p[s], k[s], np.full(k[s].shape, 10)); np.savez_compressed(src / "sup.npz", sup=sup[s], ok=ok[s], k=k[s]); mm = (g.STEP * g.UM / 1000) ** 2
        print(f"round {r}: setting {n}, kept {k.sum()} cells = {k.sum()*mm:.0f} mm2, best 15 mm square {square(k):.0%}, grid {k[s].shape}, {time.time()-t:.0f} s", flush=True)
        if k.sum() < last * 1.01: print("no more gain"); break
        last = k.sum()


if __name__ == "__main__": main()
