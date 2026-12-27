# Surfaces (PHerc0813)

Scan `20250821151723`, 9.362 µm. tifxyz: `x.tif`, `y.tif`, `z.tif` hold full-size voxel positions, one point every 20 voxels, -1 where there is no surface. One full cell is 0.0351 mm². `generations.tif` is only filled in for `plain-growpatch`; in the others it is a constant the tracer needs.

| Folder | What it is | Area |
|---|---|---:|
| `sheet1-trusted` | first sheet, after the last cut by eye: **use this one** | 415 mm² |
| `sheet1-all-kept` | the same with its less certain edges | 596 mm² |
| `sheet2-trusted` | the sheet across the gap, after the last cut by eye: **use this one** | 299 mm² |
| `sheet2-all-kept` | the same with its less certain edges | 381 mm² |
| `plain-growpatch` | GrowPatch alone, for comparison; about a quarter stays on one sheet | 768 mm² |
| `steps/` | the surfaces between the steps, in order; `sheet1-grid.npz` and `sheet1-gap.npz` are the inputs for crossing the gap | |

The lines follow the back of the sheet; the written face lies about 7 voxels further in. Not checked by a papyrus expert.
