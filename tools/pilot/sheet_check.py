"""Cell-by-cell check that a mesh stays on one sheet. For every mesh edge, the share of its length lying on the M7 surface map (within 2 voxels along the normal);
and the share of its length that runs through open space. good = both edges supported. Works on any volume object with .sample()."""
import numpy as np
from scipy import ndimage as ndi
T = np.linspace(0, 1, 11)
def edges(p, n, ok, m7, axis, todo=None, near=(-2, -1, 0, 1, 2)):
    a, b = (np.s_[:-1], np.s_[1:]) if axis == 0 else (np.s_[:, :-1], np.s_[:, 1:]); fin = ok & np.isfinite(n).all(-1); e = fin[a] & fin[b]
    out = np.full(e.shape, np.nan, np.float32)
    if todo is not None: out[e] = 1; e = e & (todo[a] | todo[b])  # links already checked in an earlier round
    if e.any():
        L = p[a][e][:, None] * (1 - T[:, None]) + p[b][e][:, None] * T[:, None]; N = n[a][e][:, None] * (1 - T[:, None]) + n[b][e][:, None] * T[:, None]
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        q = np.concatenate([(L + d * N).reshape(-1, 3) for d in near]); hit = (m7.sample(q, order=0) >= 51).reshape(len(near), *L.shape[:2]).any(0); out[e] = hit.mean(1)
    return out
def support(p, ok, m7, todo=None):
    """Per node: worst support of the (up to four) edges touching it."""
    import grow_region as g
    n = g.normals(np.where(ok[..., None], p, np.nan)); r, c = edges(p, n, ok, m7, 0, todo), edges(p, n, ok, m7, 1, todo)
    s = np.full((4,) + ok.shape, np.nan, np.float32); s[0, :-1], s[1, 1:], s[2, :, :-1], s[3, :, 1:] = r, r, c, c
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore"); return np.nanmin(s, 0), r, c
def lengths(p, ok):
    """Per node: is any grid link stretched or squeezed (nominal 20 voxels)?"""
    bad = np.zeros(ok.shape, bool)
    for ax in (0, 1):
        a, b = (np.s_[:-1], np.s_[1:]) if ax == 0 else (np.s_[:, :-1], np.s_[:, 1:]); L = np.linalg.norm(p[a] - p[b], axis=-1); w = ok[a] & ok[b] & ((L < 10) | (L > 32)); bad[a] |= w; bad[b] |= w
    return bad
def overlaps(p, ok, near=6, apart=5):
    """Nodes that sit on top of a distant part of the same mesh."""
    from scipy.spatial import cKDTree
    I = np.argwhere(ok); pairs = cKDTree(p[ok]).query_pairs(near, output_type="ndarray"); bad = np.zeros(ok.shape, bool)
    if len(pairs):
        far = abs(I[pairs[:, 0]] - I[pairs[:, 1]]).max(1) > apart
        for k in (0, 1): bad[tuple(I[pairs[far, k]].T)] = True
    return bad
def keep(sup, ok, seed, low=.55, bad=None, hole=30):
    """Connected good area around the seed. A node is dropped when most of its neighbourhood is unsupported. Only small holes are filled; real holes stay open."""
    good = ok & (np.nan_to_num(sup) >= low)
    if bad is not None: good &= ~bad
    frac = ndi.uniform_filter(good.astype(float), 5) / np.maximum(ndi.uniform_filter(ok.astype(float), 5), 1e-6)
    k = np.pad(ok & (frac > .6), 3); k = ndi.binary_opening(k, iterations=2)[3:-3, 3:-3]; lab, _ = ndi.label(k)
    if not lab[seed]: raise ValueError("the seed itself is not on a well-supported area")
    k = lab == lab[seed]; holes, m = ndi.label(~k)
    for j in range(1, m + 1):
        h = holes == j
        if h.sum() <= hole and not (h[0].any() or h[-1].any() or h[:, 0].any() or h[:, -1].any()): k |= h & ok & (~bad if bad is not None else True)
    return k & ok
