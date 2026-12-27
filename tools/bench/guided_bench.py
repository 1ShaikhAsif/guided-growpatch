"""Our two tracing methods on the cases of the public SurfNet benchmark (nestorvfx/RectoLocalScrollSolvers, MIT). Runs with that project's own python.
Plain GrowPatch (method G) is run by their bench.py; everything here starts from the files it leaves and gets nothing of the truth except the known cells.
The truth is read in one place only: score_case().

  a b c d   GrowPatch with four settings (a = G itself)
  V1        vote: at every place the position most settings agree on (within TOL voxels), no new growth
  V         vote and grow again: keep what at least 3 of 4 settings agree on and is joined to the known part, grow again from its edge, up to 3 rounds
  A         guided tracing as used on PHerc0813: keep the setting with most area on the m7 map, cut what leaves the map, grow again, up to 3 rounds;
            what was cut is bridged by the benchmark's own thin-plate rule
  AF        A, but what was cut is taken from plain GrowPatch

  guided_bench.py case --repo R --work W --out O --apprun X --name CASE [--guided] [--until T]"""
import argparse, json, os, shutil, subprocess, sys, time, traceback
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
SETTINGS = {"a": {}, "b": dict(straight_weight=.05), "c": dict(snap_weight=.4), "d": dict(straight_weight=.05, snap_weight=.4, dist_weight=.6)}
TOL, NEED, VOTE_ROUNDS, CUT_ROUNDS = 2.5, 3, 3, 3
M7 = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr"
log = lambda *a: print(*a, flush=True)


class Late(Exception): pass


class Case:
    """One case on GrowPatch's own 20-voxel grid (the grid of the seed their tool wrote)."""
    def __init__(self, a, bench, name):
        from surfnet.common import tifxyz
        from surfnet.common.geometry import grid_steps
        from surfnet.infer import grow as sg
        self.a, self.tif, self.sg, self.name, self.dir, self.out = a, tifxyz, sg, name, Path(a.work) / "cases" / name, Path(a.out) / name
        z = bench.arrays_of(self.dir); self.K, self.S = z["K"], z["S"] & ~z["K"]; self.P = np.where(self.K[..., None], z["P"].astype(np.float32).astype(np.float64), -1.0)      # known cells only
        dr, dc = grid_steps(self.P, self.K, self.K); self.steps = (sg.STEP / dr, sg.STEP / dc); r, c = np.nonzero(self.K); self.origin = (float(r.min()) % self.steps[0], float(c.min()) % self.steps[1])
        q, self.k20, _ = tifxyz.read(self.out / "grow/seed"); self.shape = self.k20.shape; self.x20 = np.where(self.k20[..., None], q, 0.)
        r, c = (np.clip(np.rint(o + np.arange(n) * s).astype(int), 0, m - 1) for o, n, s, m in zip(self.origin, self.shape, self.steps, self.K.shape)); self.s20 = self.S[r[:, None], c[None]] & ~self.k20; self.near = (r, c)
        e = np.linalg.norm(self.P[r[:, None], c[None]] - self.x20, axis=-1)[self.k20 & self.K[r[:, None], c[None]]]; self.fit = float(np.median(e)); assert self.fit < 4, f"our grid does not match their seed: {self.fit:.1f} voxels"
        self.params = json.loads((self.out / "grow/growpatch_params.json").read_text()); self.sec = {}
    def left(self):
        if self.a.until and time.time() > self.a.until: raise Late()
    def load(self, d):
        """A grown surface, cut back to the seed's grid."""
        q, v, m = self.tif.read(d); x, y = (int(round(t)) for t in m.get("grid_offset", (0, 0))); h, w = self.shape; X, V = np.zeros((h, w, 3)), np.zeros((h, w), bool)
        i0, j0 = max(0, -y), max(0, -x); i1, j1 = min(h, q.shape[0] - y), min(w, q.shape[1] - x); X[i0:i1, j0:j1] = q[i0 + y:i1 + y, j0 + x:j1 + x]; V[i0:i1, j0:j1] = v[i0 + y:i1 + y, j0 + x:j1 + x]; return np.where(V[..., None], X, 0.), V
    def reach(self, k):
        r = ndi.distance_transform_edt(~k)[self.s20 & ~k]; return int(1 + np.ceil(r.max()) + 3) if r.size else 0
    def seed(self, d, X, k):
        import tifffile
        shutil.rmtree(d, ignore_errors=True); self.tif.write(d, np.where(k[..., None], X, -1.), k, {"scale": [1 / self.sg.STEP] * 2}, overwrite=True); tifffile.imwrite(d / "generations.tif", k.astype(np.uint16)); return d
    def grow(self, seed, tag, s, gens):
        """The same call their tool makes, with our weights."""
        self.left(); dst = self.out / "ours" / f"{tag}{s}"; dst.parent.mkdir(exist_ok=True); shutil.rmtree(dst, ignore_errors=True); pf = dst.parent / f"{tag}{s}.json"; pf.write_text(json.dumps({**self.params, "generations": gens, "thread_limit": 1, **SETTINGS[s]})); t = time.time()
        try:
            r = subprocess.run([self.a.apprun, "vc_grow_seg_from_seed", "-v", self.a.m7, "-t", str(dst), "-p", str(pf), "--resume", str(seed), "--segment-name", dst.name, "--resume-opt", "skip", "--rng-seed", "0"], capture_output=True, text=True, timeout=1800, env={**os.environ, "OMP_NUM_THREADS": "1"}); why = None if r.returncode == 0 and (dst / "x.tif").exists() else f"exit {r.returncode}: {(r.stdout + r.stderr)[-600:]}"
        except subprocess.TimeoutExpired: why = "no result in 1800 s"
        self.sec[f"{tag}{s}"] = round(time.time() - t, 1)
        if why: log("   ", self.name, tag, s, "gave no surface:", why); return None
        return self.load(dst)
    def four(self, seed, tag, gens):
        g = [self.grow(seed, tag, s, gens) for s in SETTINGS]; return [x if x else (np.zeros(self.shape + (3,)), np.zeros(self.shape, bool)) for x in g]
    def first(self):
        d = self.out / "grow/growpatch"; a = self.load(d) if (d / "x.tif").exists() else (np.zeros(self.shape + (3,)), np.zeros(self.shape, bool)); return [a] + [x if x else (np.zeros(self.shape + (3,)), np.zeros(self.shape, bool)) for x in (self.grow(self.out / "grow/seed", "r0", s, self.params["generations"]) for s in "bcd")]
    def on_sheet(self, X, V):
        """Onto the sheet's grid with their own function: cells without a position are bridged."""
        return self.sg.place(self.P, self.K, self.S, np.where(V[..., None], X, -1.), V, self.steps, self.origin)[0]
    def cells(self, m):
        """A mask on the seed's grid -> on the sheet's grid (nearest)."""
        r, c = (np.clip(np.rint((np.arange(n) - o) / s).astype(int), 0, h - 1) for n, o, s, h in zip(self.K.shape, self.origin, self.steps, self.shape)); return m[r[:, None], c[None]] & self.S


def normals(X, V):
    i = ndi.distance_transform_edt(~V, return_indices=True)[1]; q = ndi.gaussian_filter(X[tuple(i)], (1, 1, 0)); n = np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)); return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def vote(G):
    """Four surfaces on one grid -> the position of the largest group within TOL voxels along the normal, and the size of that group. Ties go to plain GrowPatch."""
    X, V = np.stack([g[0] for g in G]), np.stack([g[1] for g in G]); any_ = V.any(0)
    if not any_.any(): return X[0], any_, np.zeros(any_.shape, int)
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore"); mid = np.nan_to_num(np.nanmedian(np.where(V[..., None], X, np.nan), 0))
    t = ((X - mid) * normals(mid, any_)).sum(-1); near = (abs(t[:, None] - t[None]) <= TOL) & V[:, None] & V[None]; n = near.sum(1).astype(float); n[0] += .1 * V[0]; best = n.argmax(0); m = np.take_along_axis(near, best[None, None], 0)[0]
    return (X * m[..., None]).sum(0) / np.maximum(m.sum(0), 1)[..., None], any_, m.sum(0)


def joined(k, base):
    lab, _ = ndi.label(k | base); ids = np.unique(lab[base]); return np.isin(lab, ids[ids > 0])


def agreed(n, any_, fixed, area):
    """Places at least NEED settings agree on, one step away from any disagreement, joined to what is already fixed."""
    good = (n >= NEED) & ~ndi.binary_dilation(any_ & (n < NEED) & area & ~fixed); good = np.pad(good | fixed, 2, mode="edge"); good = ndi.binary_opening(good, np.ones((3, 3)))[2:-2, 2:-2]; return joined(good | fixed, fixed)


def by_vote(c, G, keep):
    fixed, F = c.k20.copy(), c.x20.copy(); area = max(int(c.s20.sum()), 1); note = []; last = 0
    for r in range(VOTE_ROUNDS):
        X, any_, n = vote(G); X = np.where(fixed[..., None], F, X); k = agreed(n, any_, fixed, c.s20)
        if r == 0: one = (np.where(c.k20[..., None], c.x20, X), any_ | c.k20)
        keep[f"V{r}"] = k; got = int((k & c.s20).sum()); note.append(round(got / area, 4)); F, fixed = np.where(k[..., None], X, F), k; full = (np.where(k[..., None], F, X), any_ | k)
        if r == VOTE_ROUNDS - 1 or got >= .98 * area or got - last < .01 * area: break
        last = got; G = c.four(c.seed(c.out / f"ours/seed-v{r}", F, fixed), f"v{r + 1}", c.reach(fixed)); keep.setdefault("grown", {}).update({f"v{r + 1}{s}": g for s, g in zip(SETTINGS, G)})
    return one, full, fixed, note


def by_map(c, G, keep):
    """Guided tracing as in tools/pilot/rounds.py. One change: known strips can be two points wide, so the kept part must touch the known part instead of one seed point."""
    import sheet_check as sc; from seams import seams; from m7mem import Vol
    m7 = Vol(c.a.m7_https, cache=c.a.m7_cache); flaws = lambda p, ok: sc.lengths(p, ok) | seams(p, ok) | ndi.binary_dilation(sc.overlaps(p, ok), iterations=2)
    def hold(sup, ok, was, bad, low=.55, hole=30):
        good = ok & (np.nan_to_num(sup) >= low) & ~bad; frac = ndi.uniform_filter(good.astype(float), 5) / np.maximum(ndi.uniform_filter(ok.astype(float), 5), 1e-6); k = ndi.binary_opening(np.pad(ok & (frac > .6), 3), iterations=2)[3:-3, 3:-3]; k = joined(k, was); lab, m = ndi.label(~k)
        for j in range(1, m + 1):
            h = lab == j
            if h.sum() <= hole and not (h[0].any() or h[-1].any() or h[:, 0].any() or h[:, -1].any()): k |= h & ok & ~bad
        return (k & ok) | was
    def judge(g, P, was):
        zyx = lambda t: t[..., ::-1]; p, ok = zyx(g[0]), g[1] | was; p = np.where((was & ~g[1])[..., None], P, p); moved = np.linalg.norm(p - P, axis=-1) >= .5
        sup, _, _ = sc.support(p, ok, m7, ~(was & ~moved)); k = hold(sup, ok, was & ~moved if (was & ~moved).any() else was, flaws(p, ok)); p = np.where((was & (moved | ~k))[..., None], P, p); ok = k | was
        sup, _, _ = sc.support(p, ok, m7, ~was); bad = flaws(p, ok); sup[was], bad[was] = 1, False; return p, hold(sup, ok, was, bad)
    P, was = c.x20[..., ::-1].copy(), c.k20.copy(); area = max(int(c.s20.sum()), 1); note, last = [], 0
    for r in range(CUT_ROUNDS):
        J = [judge(g, P, was) for g in G if g[1].any()]
        if not J: break
        P, was = max(J, key=lambda t: t[1].sum()); P = np.where(was[..., None], P, 0.); got = int((was & c.s20).sum()); note.append(round(got / area, 4)); keep[f"A{r}"] = was.copy()
        if r == CUT_ROUNDS - 1 or got >= .98 * area or got - last < .01 * area: break
        last = got; G = c.four(c.seed(c.out / f"ours/seed-a{r}", P[..., ::-1], was), f"a{r + 1}", c.reach(was)); keep.setdefault("grown", {}).update({f"a{r + 1}{s}": g for s, g in zip(SETTINGS, G)})
    return P[..., ::-1], was, note


def pack(X, V):
    """0.05-voxel steps, small on disk."""
    lo = X[V].min(0) if V.any() else np.zeros(3); return lo, np.where(V[..., None], np.rint((X - lo) / .05) + 1, 0).clip(0, 65535).astype(np.uint16)


def score_case(bench, c, info, res, trust):
    """Their scorer, their settings (as in score_surface.py)."""
    from surfnet.eval.score import summary
    from surfnet.eval.score_gpu import score_surface
    z = bench.arrays_of(c.dir); P, V, N, K, S = z["P"], z["V"], z["N"], z["K"], z["S"]; row = {}; sp = info["spacing_vox"]
    for m, (Q, VQ) in res.items():
        r = score_surface(P, N, V, S | K, S, Q, VQ, device="cpu"); row[m] = summary(r, S, sp)
        for t, k in trust.items():                             # inside and outside the part each method vouches for
            row[m][f"in_{t}"], row[m][f"out_{t}"] = (summary(r, S & q, sp) if (S & q).any() else None for q in (k, ~k))
    return row


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["case"]); [ap.add_argument(f"--{k}", required=k in ("repo", "work", "out", "apprun", "name"), default=d) for k, d in dict(repo=None, work=None, out=None, apprun=None, name=None, m7="", m7_https=M7, m7_cache="/tmp/m7cache").items()]
    ap.add_argument("--guided", action="store_true"); ap.add_argument("--until", type=float, default=0); a = ap.parse_args(); a.repo = Path(a.repo); sys.path[:0] = [str(a.repo), str(a.repo / "benchmark")]
    import torch; torch.set_num_threads(1); import bench
    t0 = time.time(); a.m7 = a.m7 or f"{bench.load_cfg(Path(a.work))['bucket']}/" + M7.split(".com/")[1]; c = Case(a, bench, a.name); info = json.loads((c.dir / "case.json").read_text()); done = c.out / "ours.json"; old = json.loads(done.read_text()) if done.exists() else {}
    res, trust, keep, rec = {}, {}, {}, {"name": a.name, "case": info["case"], "surface": info["surface"], "location": info["location"], "cells": info["target_cells"], "fit": c.fit, "notes": {}}
    z = np.load(c.out / "ours.npz", allow_pickle=False) if old and (c.out / "ours.npz").exists() else None
    if z is not None and a.guided and "A" not in old.get("scores", {}):      # second visit: only the map-guided method is missing
        G = [(np.where(z[f"g_r0{s}"][..., :1] > 0, (z[f"g_r0{s}"] - 1.) * .05 + z[f"o_r0{s}"], 0.), z[f"g_r0{s}"][..., 0] > 0) for s in SETTINGS]; rec = old
    elif z is not None: return log(a.name, "already done")
    else: G = c.first()
    q = bench.find_result([Path(a.out)], a.name, "G")
    if "scores" not in rec:
        res["G"] = q; res.update({s: (c.on_sheet(*g), c.K | c.S) for s, g in zip("bcd", G[1:])}); one, full, k, note = by_vote(c, G, keep); rec["notes"]["V"] = note
        res["V1"], res["V"] = (c.on_sheet(*one), c.K | c.S), (c.on_sheet(*full), c.K | c.S); trust["V"] = c.cells(k); keep["final_V1"], keep["final_V"] = one, full; rec["scores"] = {}
    if a.guided:
        X, k, note = by_map(c, G, keep); rec["notes"]["A"] = note; res["A"] = (c.on_sheet(X, k), c.K | c.S); f = G[0]; keep["final_A"] = (X, k); res["AF"] = (c.on_sheet(np.where(k[..., None], X, f[0]), k | f[1]), c.K | c.S); trust["A"] = c.cells(k); res["G"] = q
    row = score_case(bench, c, info, res, trust); [rec["scores"].setdefault(m, {}).update(v) for m, v in row.items()]; rec["seconds"] = {**rec.get("seconds", {}), **c.sec}; rec["total_seconds"] = round(rec.get("total_seconds", 0) + time.time() - t0, 1)
    out = dict(z) if z is not None else {}; surf = {**{f"r0{s}": g for s, g in zip(SETTINGS, G)}, **keep.pop("grown", {}), **{n: keep.pop(n) for n in list(keep) if n.startswith("final_")}}
    for n, g in surf.items(): out[f"o_{n}"], out[f"g_{n}"] = pack(*g)
    out.update({f"k_{n}": np.packbits(v) for n, v in keep.items()}); out.update(shape=c.shape, k20=c.k20, s20=c.s20, steps=c.steps, origin=c.origin); np.savez_compressed(c.out / "ours.npz", **out); done.write_text(json.dumps(rec)); shutil.rmtree(c.out / "ours", ignore_errors=True)
    log(f"{a.name}: done in {time.time()-t0:.0f} s, growing {sum(c.sec.values()):.0f} s; agreed part by round {rec['notes'].get('V')}, on-map part {rec['notes'].get('A')}")


if __name__ == "__main__":
    try: main()
    except Late: log("stopped at the time limit"); sys.exit(3)
    except Exception: traceback.print_exc(); sys.exit(1)
