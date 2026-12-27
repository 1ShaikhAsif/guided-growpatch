"""One zarr level read over https: compressed pieces kept in a shared folder, a few in memory."""
import json, os, time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
import numpy as np
from numcodecs import get_codec
from scipy.ndimage import map_coordinates
class Vol:
    def __init__(self, url, cache=None, keep=24, workers=8):
        self.url, self.cache, self.keep, self.workers, self.mem = url.rstrip("/") + "/0/", cache and Path(cache), keep, workers, OrderedDict(); m = json.loads(self.raw(".zarray"))
        self.shape, self.chunk = np.array(m["shape"]), np.array(m["chunks"]); self.sep = m.get("dimension_separator", "."); self.codec = get_codec(m["compressor"]) if m["compressor"] else None
    def raw(self, k):
        f = self.cache and self.cache / k.replace("/", "_")
        if f and f.exists(): return f.read_bytes() or None
        for t in range(6):
            try:
                with urlopen(self.url + k, timeout=60) as r: b = r.read(); assert len(b) == int(r.headers.get("Content-Length", len(b))), "short read"; break
            except HTTPError as e:
                if e.code == 404: b = None; break
                if t == 5: raise
            except (OSError, AssertionError):
                if t == 5: raise
            time.sleep(1.5 ** t)
        if f: f.parent.mkdir(parents=True, exist_ok=True); g = f.with_name(f"{f.name}.{os.getpid()}.{id(b)}"); g.write_bytes(b or b""); g.replace(f)
        return b
    def load(self, ids):
        miss = [i for i in ids if i not in self.mem]
        if miss:
            with ThreadPoolExecutor(self.workers) as ex: self.mem.update(zip(miss, ex.map(lambda i: self.raw(self.sep.join(map(str, i))), miss)))
        for i in ids: self.mem.move_to_end(i)
        while len(self.mem) > max(self.keep, len(ids)): self.mem.popitem(last=False)
    def arr(self, i):
        r = self.mem[i]; return None if r is None else np.frombuffer(self.codec.decode(r) if self.codec else r, np.uint8).reshape(self.chunk)
    def sample(self, zyx, order=1):
        out = np.zeros(len(zyx), np.float32); home = np.floor(zyx).astype(int) // self.chunk; ids, inv = np.unique(home, axis=0, return_inverse=True); inv = inv.ravel()
        for i, idx in zip(ids, np.split(np.argsort(inv, kind="stable"), np.cumsum(np.bincount(inv))[:-1])):
            hi = (np.floor(zyx[idx]).astype(int) - i * self.chunk).max(0) + 1 >= self.chunk; nb = [(tuple(int(v) for v in i + d), d) for d in np.ndindex(2, 2, 2) if all(h or not x for h, x in zip(hi, d))]     # neighbours only where points touch them
            nb = [(n, d) for n, d in nb if all(0 <= a * c < s for a, c, s in zip(n, self.chunk, self.shape))]; self.load([n for n, _ in nb]); b = np.zeros(self.chunk + 1, np.uint8)
            for n, d in nb:
                a = self.arr(n)
                if a is not None: b[tuple(slice(-1, None) if x else slice(0, -1) for x in d)] = a[tuple(slice(0, 1) if x else slice(None) for x in d)]
            out[idx] = map_coordinates(b, (zyx[idx] - i * self.chunk).T, order=order, output=np.float32)
        return out
