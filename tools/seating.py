#!/usr/bin/env python3
"""Is the segment surface sitting on the papyrus sheet? Measured from a rendered surface volume.

A surface volume (layers-zarr) is the CT sampled along the mesh normals: layer c (the middle one)
is the mesh itself and layer c+k is k voxels along the normal. If the mesh is seated on the
papyrus, the brightness profile along the normal peaks at (or very near) layer c and is darker
one sheet-gap away on both sides.

This applies the seating score of neg-0/vesuvius-research (v010/v012, MIT), computed there
from 600 random mesh points on the level-2 (~35 um) scroll volume, to every 16 px block of
the level-0 surface volume instead:
    profile  = mean brightness per layer (all on-blocks), smoothed with a 3-tap box
    gap      = first local minimum of the symmetric profile 0.5*(I[c+d] + I[c-d]), d = 1..c
    C, A, B  = brightness at layer c, c+gap, c-gap         (per block)
    on       = C > 40 ; coverage = mean(on)
    score    = mean_on(C - (A + B)/2) * coverage            ("seated" if >= 15 in their protocol)
plus things the single number hides:
    peak offset = argmax of each block's smoothed profile minus c (where the sheet really is)
    |offset|<=3 = fraction of blocks whose sheet peak is within 3 layers of the mesh

Usage: seating.py SURFACE.zarr [--roi Y0 Y1 X0 X1] [--label NAME]
Reads one layer at a time (fits in ~200 MB RAM).
"""
import argparse
import numpy as np
import zarr

B = 16


def blockmean(a):
    h, w = a.shape
    return a[:h // B * B, :w // B * B].reshape(h // B, B, w // B, B).mean((1, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zarr_path")
    ap.add_argument("--roi", type=int, nargs=4)
    ap.add_argument("--label", default=None)
    a = ap.parse_args()
    vol = zarr.open_group(a.zarr_path, mode="r")["0"]
    Z, H, W = vol.shape
    y0, y1, x0, x1 = a.roi if a.roi else (0, H, 0, W)
    prof, full = [], None
    for k in range(Z):
        lay = np.asarray(vol[k, y0:y1, x0:x1])
        prof.append(blockmean(lay.astype(np.float32)))
        cov = blockmean((lay > 0).astype(np.float32)) == 1  # block fully inside the surface
        full = cov if full is None else (full & cov)
        del lay
    P = np.stack(prof)[:, full]                  # (Z, nblocks)
    c = (Z - 1) // 2                             # mesh layer (31 -> 15, 28 -> 13)
    k3 = np.ones(3) / 3
    mean = np.convolve(P.mean(1), k3, mode="same")
    sym = np.array([0.5 * (mean[c + d] + mean[c - d]) for d in range(1, min(c, Z - 1 - c) + 1)])
    gap = next((d + 1 for d in range(1, len(sym) - 1) if sym[d] <= sym[d - 1] and sym[d] <= sym[d + 1]),
               int(np.argmin(sym)) + 1)
    C, A, Bm = P[c], P[c + gap], P[c - gap]
    on = C > 40
    coverage = on.mean()
    contrast = (C - 0.5 * (A + Bm))[on].mean() if coverage >= .25 else float("nan")
    score = contrast * coverage if coverage >= .25 else -1.0
    Ps = np.apply_along_axis(lambda v: np.convolve(v, k3, mode="same"), 0, P)
    inner = Ps[2:-2]                             # ignore zero-padded ends
    off = inner.argmax(0) + 2 - c
    near = (np.abs(off) <= 3).mean()
    verdict = "seated" if score >= 15 else ("partial" if score > 3 else "not seated")
    name = a.label or a.zarr_path
    print(f"{name}\n  layers {Z} (mesh = layer {c}), {P.shape[1]} blocks, gap {gap} layers, "
          f"coverage {coverage:.2f}\n  score {score:.2f} -> {verdict} (neg-0 thresholds)   "
          f"contrast/centre {contrast / C[on].mean():.3f}\n  sheet peak offset: median {np.median(off):+.0f}, "
          f"IQR {np.percentile(off, 25):+.0f}..{np.percentile(off, 75):+.0f}, within 3 layers: {near:.0%}\n"
          f"  mean profile: " + " ".join(f"{v:.0f}" for v in P.mean(1)), flush=True)


if __name__ == "__main__":
    main()
