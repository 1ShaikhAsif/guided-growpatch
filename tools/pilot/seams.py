"""Cells where a mesh suddenly tilts against its surroundings: seams where two growth fronts met, or tiny folds."""
import numpy as np
from scipy import ndimage as ndi
def seams(p, ok, angle=30, size=2.5):
    import grow_region as g
    n = g.normals(np.where(ok[..., None], p, np.nan)); f = np.isfinite(n).all(-1); m = np.stack([ndi.gaussian_filter(np.where(f, n[..., k], 0.), size) for k in range(3)], -1); m /= np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-9)
    return ndi.binary_dilation(f & ((np.where(f[..., None], n, 0) * m).sum(-1) < np.cos(np.radians(angle))), iterations=1)
