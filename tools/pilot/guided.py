"""Guided tracing: cut away the parts of a mesh that leave their sheet, optionally pull it to hand-placed points, and grow on from the good edge.
  save_mesh / prune / corrections / resume are used by the round runner below and by the local test."""
import json, os, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grow_region as g, sheet_check as sc


def save_mesh(path, p, ok, gen, meta_from=None):
    path.mkdir(parents=True, exist_ok=True); q = np.where(ok[..., None], p, -1).astype(np.float32)
    for k, c in enumerate("zyx"): Image.fromarray(q[..., k]).save(path / f"{c}.tif")
    Image.fromarray(np.where(ok, np.maximum(gen, 1), 0).astype(np.uint16)).save(path / "generations.tif")
    box = lambda f: [float(f(q[..., k][ok])) for k in (2, 1, 0)]
    (path / "meta.json").write_text(json.dumps(dict(type="seg", format="tifxyz", uuid=path.name, source="guided.py", scale=[1 / g.STEP] * 2, bbox=[box(np.min), box(np.max)], max_gen=int(gen[ok].max()))))


def corrections(path, lines):
    """lines: list of point lists in (x, y, z). The first point of each line must lie on the good surface; the rest walk away from it along the sheet."""
    path.write_text(json.dumps(dict(vc_pointcollections_json_version="1", collections={str(i + 1): dict(name=f"c{i+1}", color=[1, 0, 0], metadata=dict(winding_is_absolute=False),
        points={str(100 * (i + 1) + j): dict(p=[float(v) for v in q], creation_time=0, wind_a=None) for j, q in enumerate(l)}) for i, l in enumerate(lines)})))


def resume(src, dst, m7_root, grids, add, corr=None, threads=4, timeout=1500, log=None, **params):
    """Grow `add` more generations from src. All kept points count as one old generation, so growth starts from every open edge at once."""
    dst.mkdir(parents=True, exist_ok=True); start = json.loads((src / "meta.json").read_text())["max_gen"]
    par = dict(mode="resume", generations=start + add, thread_limit=threads, step_size=g.STEP, voxelsize=g.UM, cache_size=1_000_000_000, min_area_cm=0, **params)
    if grids and Path(grids).exists(): par["normal_grid_path"] = str(grids)
    pf = dst.parent / (dst.name + "-params.json"); pf.write_text(json.dumps(par, indent=1))
    cmd = [os.environ["VC_GROW"], "-v", str(m7_root), "-t", str(dst), "-p", str(pf), "--resume", str(src), "--segment-name", dst.name, "--rng-seed", str(params.get("rng", 7))]
    if corr: cmd += ["--correct", str(corr)]
    with open(log or dst.parent / (dst.name + ".log"), "w") as f: subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=timeout)
