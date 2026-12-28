"""Figure 2: flat views of surfaces side by side at one scale, made from surface_view.py files. The first two are placed so that the seed (ring) is at the
same height. Orange tint: the automatic check says this part has left the sheet. Blue line: what was kept after the last cut by eye.
  surface_figure.py out.png PLAIN.npz GUIDED.npz GUIDED_TRUSTED.npz [SECOND.npz]"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
A, B, T = (np.load(f) for f in sys.argv[2:5]); C = np.load(sys.argv[5]) if len(sys.argv) > 5 else None; K, MM, ORANGE, BLUE = int(A["px"]), 20 * 9.362 / 1000, np.array([235, 110, 20.]), (0, 110, 255); big = lambda m: np.kron(m, np.ones((K, K), bool))
def cells(z): i = z["img"][0]; return i.reshape(i.shape[0] // K, K, -1, K).any((1, 3))   # grid cells that could be drawn
def picture(z):
    g = np.clip((z["img"][0].astype(float) - 35) / 125, 0, 1) * 245; rgb = np.repeat(g[..., None], 3, 2); cell = big(cells(z)); bad = cell & ~big(z["good"][:-1, :-1]); rgb[bad] = .6 * rgb[bad] + .4 * ORANGE; rgb[~cell] = 255; return rgb.astype(np.uint8)
def box(z): r, c = np.where(z["ok"]); return np.array([r.min() - 1, c.min() - 1]) - z["seed"], np.array([r.max() + 2, c.max() + 2]) - z["seed"]
def framed(im, z, lo, hi, fill):
    h, w = (hi - lo) * K; out = np.full((h, w) + im.shape[2:], fill, im.dtype); y, x = (lo + z["seed"]) * K; ya, xa, yb, xb = max(y, 0), max(x, 0), min(y + h, im.shape[0]), min(x + w, im.shape[1]); out[ya - y:yb - y, xa - x:xb - x] = im[ya:yb, xa:xb]; return out
area = lambda m: m.sum() * MM ** 2; (a0, a1), (b0, b1) = box(A), box(B); top, end = min(a0[0], b0[0]), max(a1[0], b1[0]); rows = lambda l, h: (np.array([top, l[1]]), np.array([end, h[1]])); todo = [(A, "Plain GrowPatch", *rows(a0, a1), None), (B, "Guided GrowPatch", *rows(b0, b1), T)] + ([(C, "Next sheet, across the gap (guided)", *box(C), None)] if C is not None else [])
F, G = ImageFont.load_default(46), ImageFont.load_default(36); GAP, TOP = 60, 130; panels = []
for z, name, l, h, t in todo:
    im = framed(picture(z), z, l, h, 255)
    if t is not None: m = framed(big(cells(t)), t, l, h, False); im[ndi.binary_dilation(m, iterations=4) & ~ndi.binary_erosion(m, iterations=4)] = BLUE
    page = Image.new("RGB", (im.shape[1], (end - top) * K + TOP), "white"); page.paste(Image.fromarray(im), (0, TOP)); d = ImageDraw.Draw(page); d.text((0, 0), name, fill="black", font=F); d.text((0, 62), f"{area(z['ok']):.0f} sq mm, of which {area(z['good']):.0f} on one sheet", fill="black", font=G)
    if z is not C: y, x = -l * K + [TOP, 0]; d.ellipse([x - 22, y - 22, x + 22, y + 22], outline=(0, 220, 255), width=9)
    panels.append(page)
W = sum(p.width for p in panels) + GAP * (len(panels) - 1); out = Image.new("RGB", (W, max(p.height for p in panels) + 70), "white"); x = 0
for p in panels: out.paste(p, (x, 0)); x += p.width + GAP
d = ImageDraw.Draw(out); n = round(5 / MM * K); y = out.height - 40; d.line([(0, y), (n, y)], fill="black", width=9); d.text((n + 20, y - 24), "5 mm", fill="black", font=G); out.save(sys.argv[1], optimize=True); print(out.size)
