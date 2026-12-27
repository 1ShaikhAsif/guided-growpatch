"""Grow one scroll surface (PHerc0800 unless VC_SCROLL says otherwise) around a seed with VC3D, render the CT along it and score the fit.

Only the needed M7, normal-grid and CT pieces are copied from the public bucket. Stages are resumable.
  VC_GROW=/path/to/vc_grow_seg_from_seed python grow_region.py --name z11072 --seed X Y Z --half 600 --generations 30
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
from numcodecs import get_codec
from PIL import Image
from scipy.ndimage import map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_normal_grid_roi import check

SCROLL = os.environ.get("VC_SCROLL", "PHerc0800")  # use a separate --work folder per scroll
VOLUME, UM, KEV = {"PHerc0800": ("20250521135224", 8.64, 116), "PHerc0125": ("20250821151825", 9.362, 113),
                   "PHerc0813": ("20250821151723", 9.362, 113)}[SCROLL]
BUCKET = f"https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/{SCROLL}/"
SURF = f"representations/predictions/surfaces/{VOLUME}-surface-20260413222639-surface-m7-L0-th0.2"
M7, GRIDS = SURF + ".zarr/", SURF + ".normal-grids/"
CT = f"volumes/{VOLUME}-{UM:.3f}um-1.2m-{KEV}keV-masked.zarr/"
STEP = 20
ABSENT = set()  # all-zero chunks already known to be missing


def fetch(key, path, optional=False):
    """Download once, atomically. A missing optional object is an all-zero chunk."""
    if path.exists():
        return True
    for attempt in range(6):
        try:
            with urlopen(BUCKET + key, timeout=60) as r:
                data = r.read()
                if len(data) != int(r.headers["Content-Length"]):
                    raise OSError("short read")
            break
        except HTTPError as e:
            if e.code == 404 and optional:
                ABSENT.add(key)
                return False
            if e.code < 500 or attempt == 5:
                raise
        except OSError:
            if attempt == 5:
                raise
        time.sleep(2 ** attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)
    return True


def fetch_all(jobs, workers):
    jobs = [j for j in jobs if not j[1].exists() and j[0] not in ABSENT]
    if not jobs:
        return
    t = time.time()
    with ThreadPoolExecutor(workers) as pool:
        got = sum(pool.map(lambda j: fetch(*j), jobs))
    print(f"  {got}/{len(jobs)} objects ready in {time.time()-t:.0f} s", flush=True)


class Volume:
    """Sparse local mirror of one zarr level. Absent chunks read as zero."""
    def __init__(self, key, root):
        self.key, self.root = key, root
        fetch(key + "0/.zarray", root / "0/.zarray")
        # Describe only level 0. The published attributes list pyramid levels that are not copied.
        (root / ".zgroup").write_text('{"zarr_format": 2}')
        (root / ".zattrs").write_text(json.dumps({"multiscales": [{"version": "0.4",
            "axes": [{"name": n, "type": "space"} for n in "zyx"],
            "datasets": [{"path": "0", "coordinateTransformations": [{"type": "scale", "scale": [1, 1, 1]}]}]}]}))
        meta = json.loads((root / "0/.zarray").read_text())
        self.shape, self.chunk = np.array(meta["shape"]), np.array(meta["chunks"])
        self.sep = meta.get("dimension_separator", ".")
        self.codec = get_codec(meta["compressor"]) if meta["compressor"] else None

    def ready(self, ids, workers):
        names = ["0/" + self.sep.join(map(str, i)) for i in ids]
        fetch_all([(self.key + n, self.root / n, True) for n in names], workers)

    def box_ids(self, low, high):
        a, b = np.maximum(low, 0) // self.chunk, np.minimum(high, self.shape - 1) // self.chunk
        return [(i, j, k) for i in range(a[0], b[0]+1) for j in range(a[1], b[1]+1) for k in range(a[2], b[2]+1)]

    def sample(self, zyx, workers=8, order=1):
        """Interpolate at (N, 3) points, one chunk in memory at a time."""
        out = np.zeros(len(zyx), np.float32)
        home = np.floor(zyx).astype(int) // self.chunk
        ids, inv = np.unique(home, axis=0, return_inverse=True)
        inv = inv.ravel()
        need = {tuple(i + d) for i in ids for d in np.ndindex(2, 2, 2) if ((i + d) * self.chunk < self.shape).all()}
        self.ready(sorted(need), workers)
        groups = np.split(np.argsort(inv, kind="stable"), np.cumsum(np.bincount(inv))[:-1])
        for i, idx in zip(ids, groups):
            block = np.zeros(self.chunk + 1, np.uint8)
            for d in np.ndindex(2, 2, 2):
                part = self.chunk_array(tuple(i + d))
                if part is None:
                    continue
                src = tuple(slice(0, 1) if x else slice(None) for x in d)
                dst = tuple(slice(-1, None) if x else slice(0, -1) for x in d)
                block[dst] = part[src]
            out[idx] = map_coordinates(block, (zyx[idx] - i * self.chunk).T, order=order, output=np.float32)
        return out

    def chunk_array(self, i):
        p = self.root / ("0/" + self.sep.join(map(str, i)))
        if not p.exists():
            return None
        raw = p.read_bytes()
        return np.frombuffer(self.codec.decode(raw) if self.codec else raw, np.uint8).reshape(self.chunk)


def load_mesh(path):
    p = np.stack([np.asarray(Image.open(path / f"{c}.tif"), np.float64) for c in "zyx"], -1)
    return p, (p > 0).all(-1)


def normals(p):
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def render(p, ok, volume, out, layers, workers):
    """65-layer CT along the normals at native pixel pitch, written as an uncompressed zarr (Z, Y, X)."""
    import zarr
    h, w = p.shape[0] - 1, p.shape[1] - 1
    full = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]
    n = normals(np.where(ok[..., None], p, np.nan))
    good = np.isfinite(n).all(-1)
    full &= good[:-1, :-1] & good[1:, :-1] & good[:-1, 1:] & good[1:, 1:]
    group = zarr.open_group(str(out), mode="w", zarr_format=2)
    a = group.create_array("0", shape=(layers, h * STEP, w * STEP), chunks=(layers, 128, 128), dtype="u1")
    r, c = np.nonzero(full)
    f = np.arange(STEP) / STEP
    v, u = np.meshgrid(f, f, indexing="ij")
    W = np.stack([(1-v)*(1-u), v*(1-u), (1-v)*u, v*u], -1).reshape(-1, 4)
    corner = [(0, 0), (1, 0), (0, 1), (1, 1)]
    P = np.stack([p[r+i, c+j] for i, j in corner], 1)
    N = np.stack([n[r+i, c+j] for i, j in corner], 1)
    band = 16  # mesh rows per pass keeps memory bounded
    for start in range(0, h, band):
        sel = np.flatnonzero((r >= start) & (r < start + band))
        if not len(sel):
            continue
        rows = min(band, h - start)
        buf = np.zeros((layers, rows * STEP, w * STEP), np.uint8)
        base = np.einsum("kc,ncd->nkd", W, P[sel])
        direction = np.einsum("kc,ncd->nkd", W, N[sel])
        direction /= np.linalg.norm(direction, axis=-1, keepdims=True)
        for k in range(layers):
            val = volume.sample((base + (k - layers // 2) * direction).reshape(-1, 3), workers)
            tile = np.clip(np.rint(val), 0, 255).astype(np.uint8).reshape(len(sel), STEP, STEP)
            for t, i in zip(tile, sel):
                y, x = (r[i] - start) * STEP, c[i] * STEP
                buf[k, y:y+STEP, x:x+STEP] = t
        a[:, start*STEP:start*STEP + rows*STEP] = buf
        print(f"  rendered rows {start}-{start+rows} of {h}", flush=True)


def fit_report(p, ok, m7):
    """How well the nodes sit on M7, and where neighbouring nodes change sheet."""
    n = normals(np.where(ok[..., None], p, np.nan))
    use = ok & np.isfinite(n).all(-1)
    t = np.arange(-8, 9)
    q = (p[use][:, None] + t[None, :, None] * n[use][:, None]).reshape(-1, 3)
    s = m7.sample(q).reshape(-1, len(t)) >= 51
    # Along each mesh edge a surface that stays on one sheet should stay on or beside M7.
    def broken(axis):
        a, b = (np.s_[:-1], np.s_[1:]) if axis == 0 else (np.s_[:, :-1], np.s_[:, 1:])
        e = use[a] & use[b]
        if not e.any():
            return 0, 0
        f = np.linspace(0, 1, 11)[None, :, None]
        line = p[a][e][:, None] * (1 - f) + p[b][e][:, None] * f
        near = np.zeros(line.shape[:2], bool)
        for d in (-3, -1.5, 0, 1.5, 3):
            near |= (m7.sample((line + d * n[a][e][:, None]).reshape(-1, 3)) >= 51).reshape(near.shape)
        return int((near.mean(1) < .5).sum()), int(e.sum())
    b0, b1 = broken(0), broken(1)
    return dict(nodes=int(ok.sum()), scored_nodes=int(use.sum()), on_m7=float(s[:, 8].mean()),
                m7_within_3=float(s[:, 5:12].any(1).mean()), weak_edges=b0[0] + b1[0], edges=b0[1] + b1[1],
                weak_edge_note="edges with M7 support on under half their length: possible sheet jumps or gaps")


def trim_empty(grids, low, high):
    """Pull the box in (in place) where its outermost slices are empty, i.e. beyond the scroll."""
    for k, d in enumerate(("yz", "xz", "xy")):
        full = lambda i: (grids / d / f"{i:06d}.grid").stat().st_size > 0
        while high[k] > low[k] and not full(high[k] + 1):
            high[k] -= 1
        while high[k] > low[k] and not full(low[k]):
            low[k] += 1


def grow(a, work, out, mesh, m7, low, high, stage):
    x, y, z = a.seed
    m7.ready(m7.box_ids(low[::-1], high[::-1] + 1), a.workers)
    if m7.sample(np.array([[z, y, x]], float))[0] < 51:
        sys.exit("Seed is not on the M7 surface. Pick another seed.")
    stage("copy normal grids")
    grids = work / "grids"
    fetch(GRIDS + "metadata.json", grids / "metadata.json")
    names = [f"{d}/{i:06d}.grid" for d, lo, hi in zip(("yz", "xz", "xy"), low, high) for i in range(lo, hi + 2)]
    fetch_all([(GRIDS + n, grids / n) for n in names], a.workers)
    trim_empty(grids, low, high)
    check(grids, low.tolist(), high.tolist())
    stage("grow")
    mesh.mkdir(exist_ok=True)
    if not (mesh / "x.tif").exists():
        params = out / "params.json"
        params.write_text(json.dumps(dict(mode="seed", generations=a.generations, thread_limit=a.threads,
            step_size=STEP, voxelsize=UM, cache_size=1_000_000_000 if a.half > 300 else 60_000_000,
            min_area_cm=0, normal_grid_path=str(grids)), indent=2))
        with open(out / "grow.log", "w") as log:
            subprocess.run([os.environ["VC_GROW"], "-v", str(work / "m7.zarr"), "-t", str(mesh), "-p", str(params),
                            "--seed", *map(str, a.seed), "--rng-seed", str(a.rng_seed), "--segment-name", "mesh"],
                           stdout=log, stderr=subprocess.STDOUT, check=True, timeout=a.grow_timeout)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", required=True)
    ap.add_argument("--seed", type=int, nargs=3, required=True, metavar=("X", "Y", "Z"))
    ap.add_argument("--half", type=int, default=600, help="half width of the copied box in voxels")
    ap.add_argument("--generations", type=int, default=25)
    ap.add_argument("--rng-seed", type=int, default=242)
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--layers", type=int, default=65)
    ap.add_argument("--work", type=Path, default=Path("pilot-work"))
    ap.add_argument("--score-only", action="store_true", help="score an already grown mesh; copies only the pieces it touches")
    ap.add_argument("--grow-timeout", type=int, default=2400)
    a = ap.parse_args()
    # Corners grow diagonally, so they travel up to sqrt(2) steps per generation.
    if not a.score_only and a.generations * STEP * 1.45 + 2 * STEP > a.half:
        ap.error("--half must exceed generations x 29 + 40, or growth can reach missing data")
    work = a.work.resolve()
    out = work / a.name
    out.mkdir(parents=True, exist_ok=True)
    low, high = np.array(a.seed) - a.half, np.array(a.seed) + a.half
    report = dict(scroll=SCROLL, name=a.name, seed_xyz=a.seed, half=a.half, generations=a.generations, rng_seed=a.rng_seed, seconds={})

    def stage(label):
        print(f"[{time.strftime('%H:%M:%S')}] {label}", flush=True)
        report["seconds"][label] = time.time()

    stage("copy M7")
    m7 = Volume(M7, work / "m7.zarr")
    low, high = np.maximum(low, 2), np.minimum(high, m7.shape[::-1] - 4)  # a big box may stick out of the scan
    mesh = out / "mesh"
    if not a.score_only:
        grow(a, work, out, mesh, m7, low, high, stage)
    p, ok = load_mesh(mesh)
    outside = ok & ((p < low[::-1] + 2) | (p > high[::-1] - 2)).any(-1)
    if outside.any():
        # Points beyond the box had no grid data. Drop their ring, everything later, and two rings before it.
        ring = np.asarray(Image.open(mesh / "generations.tif"))
        last = int(ring[outside].min()) - 3
        ok &= ring <= last
        report["trimmed"] = dict(points_outside=int(outside.sum()), last_ring_kept=last, last_ring_grown=int(ring.max()))
        print(f"  {outside.sum()} points left the copied box; kept rings up to {last}", flush=True)
    r, c = np.nonzero(ok)
    crop = np.s_[r.min():r.max()+1, c.min():c.max()+1]
    p, ok = p[crop], ok[crop]
    report["mesh_crop_rows_cols"] = [int(r.min()), int(r.max())+1, int(c.min()), int(c.max())+1]
    report["area_mm2_grid"] = float(ok.sum() * (STEP * UM / 1000) ** 2)
    stage("check fit to M7")
    report["m7"] = fit_report(p, ok, m7)
    stage("render CT")
    vol = out / "surface.zarr"
    render(p, ok, Volume(CT, work / "ct.zarr"), vol, a.layers, a.workers)
    stage("seating")
    text = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "seating.py"), str(vol),
                           "--label", a.name], capture_output=True, text=True, check=True).stdout
    report["seating"] = text.splitlines()
    stage("done")
    t = list(report["seconds"].items())
    report["seconds"] = {k: round(t[i+1][1] - v, 1) for i, (k, v) in enumerate(t[:-1])}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
