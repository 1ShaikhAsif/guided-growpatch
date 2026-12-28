# Guided GrowPatch: grow, cut what leaves the sheet, grow again

*Vesuvius Challenge, December 2026 Progress Prize entry.*

VC3D's GrowPatch follows a papyrus sheet well for a few millimetres and then slips onto a neighbour. This small wrapper looks for where that happens, cuts it away, and restarts from the good edge, round after round, without hand-placed points.

- **One large place on PHerc0813:** the area that stays on one sheet grew from 198 to 578 mm², measured with our own check.
- **A public benchmark on another scroll, with known answers:** no better than plain GrowPatch.

Both results are below. We think the second matters as much as the first.

## What it did on PHerc0813

The guided run started from the good part of the plain one. We found no published surface for this scroll when we looked on 24 December 2026.

| | Plain GrowPatch | Guided GrowPatch |
|---|---:|---:|
| Area grown | 768 mm² | 596 mm² |
| Area that stays on one sheet (same automatic check, run fresh on both finished surfaces) | 198 mm² | 578 mm² |
| The same, with our later tilt check added | 198 mm² | 555 mm² |
| Area left after the last cut by eye | not done | 415 mm² |
| Best 15 × 15 mm square on the sheet | 72% | 98% |

The same tool then traced the *next* sheet, starting from the far side of an open gap measured in the CT: 299 mm² after cutting by eye. Together 714 mm² of two facing sheets. Computer time was about 100 minutes on one 4-core rented machine, roughly 20 US cents.

**This was not fully automatic.** Between runs we looked at side views and cut parts by eye: once on the first sheet, twice on the second, and once more on each finished surface. After the first cut on sheet one we also told the tracer which directions to grow in. Every cut is listed under "Repeat our runs".

![Before and after](figures/tracing-before-after.png)

*Figure 1: both surfaces in the same three CT slices, at a quarter, half and three quarters of the height they share (heights fixed before looking). Plain GrowPatch (orange) leaves the sheet, crosses open space and continues on other layers. The guided surface (blue, after the last cut by eye) stays on the sheet along the gap and stops where it is no longer certain. The hole in the blue line in the middle slice is a real tear: 70 to 150 voxels higher the two parts join into one sheet. In sharp folds the guided surface cuts the corner by roughly 10 voxels.*

![The surfaces laid flat](figures/surface-side-by-side.png)

*Figure 2: the same surfaces laid flat, so that the papyrus fibres can be seen (CT brightness, mean of 2 to 6 voxels in from the mesh; same depth and contrast for all three; no ink model). The blue ring is the shared seed. **Orange:** our automatic check says the surface has left the sheet. Plain GrowPatch runs into folds and gaps there and goes on along other layers, so fibres are visible in the orange part too: a flat picture alone does not show a jump, Figure 1 does. **Blue line:** what we kept of the first sheet after the last cut by eye (415 mm²). Dark patches are open space or missing papyrus.*

## Public benchmark: no clear gain over plain GrowPatch

We ran the [benchmark by M. Nestorović](https://github.com/nestorvfx/RectoLocalScrollSolvers) (SurfNet, commit 54435f4) on PHerc0139, on its 44 cases that go beyond a known edge. The rules were written down before the run. We chose between our versions on 26 practice cases from other sheets, and opened the test scores only after writing the choice down. These dates are our own; nobody outside witnessed them.

| Method | Score (100 is best) | Minus plain GrowPatch (95% interval) | Failed cases | Growing time |
|---|---:|---:|---:|---:|
| Plain GrowPatch | 83.6 | | 10 | 1x |
| Guided by the m7 map (steps 1 to 4 below) | 83.6 | 0.0 (-2.1 to +1.5) | 13 | 5.5x |
| Vote of the four settings, then grow again (chosen on practice cases) | 84.1 | +0.5 (-1.0 to +1.5) | 8 | 5.1x |
| GrowPatch then SurfNet (published, not run by us) | 84.9 | +1.3 | 7 | |

- Our plain GrowPatch runs match the published ones: 0.02 points apart on average over 49 cases.
- The benchmark version has no cutting by eye and stays inside each case's area.
- **The m7 surface map is patchy on this scroll.** Our map check accepted only 75%, 81% and 4% of a *correct* sheet at three places we tried beforehand (w054, w055, not in the benchmark). A check that rejects correct papyrus cannot guide well.
- **Disagreement between the four settings is a useful but weak warning.** Where they disagree, 47% of plain GrowPatch's area is on the wrong sheet, against 8% elsewhere. But this marks only 2.4% of the area and catches 13% of the errors: four runs often make the same mistake.
- We reached only 5 of the benchmark's other 36 cases (holes, two sides, patches), too few to report as a result.

**So the gain on PHerc0813 is shown for one place only**, and by our own check, not against a known answer. We would try this tool where m7 is clean and the area is large, and would not expect it to beat plain GrowPatch over a few millimetres.

Rules, choice and all scores: [`bench/`](bench).

## How it works

1. **Grow** about 10 to 13 generations with `vc_grow_seg_from_seed --resume`, four settings side by side.
2. **Check every link** between neighbouring points: it must lie on the organisers' m7 surface map within 2 voxels. Stretched links, points that sit on top of another part of the mesh, and sudden tilts (where two growth fronts met) are flagged as well.
3. **Cut** what fails, keep the connected good part, and put earlier points back if the new growth moved them somewhere worse.
4. Keep the best of the four and **repeat** until less than 1% is gained.
5. **Look** at side views about every 2 mm and cut what the check cannot see.
6. **Cross a gap:** measure where the next sheet's face lies across open space, turn that into a starting patch, and repeat.

Input and output are tifxyz surfaces, the format VC3D uses.

## How accurate is it?

**Test with a known answer (PHerc0813):** we cut away part of a good patch and let the tool grow it back, with each of the four settings.
- Of the new points near the known area, 79 to 82% came back within 3 voxels; median error 1.1 to 1.2 voxels. Our own limit was 80%, so one setting missed it.
- About a fifth of the new points grew beyond the known area and could not be compared. **Counting all of those as wrong, the figure is 62 to 65%.** The true value lies between.

**Limits we set and missed on the second sheet:** 299 mm² against 300; and 83% of points within 4 voxels of the separately measured face against 90%. We widened that second limit to 8 voxels during the work, because the sheet itself is 5 to 15 voxels thick (then 97%).

**The finished surfaces checked again from scratch:** 399 of 415 mm² pass on the first sheet and 277 of 299 mm² on the second. The rest was accepted in an earlier round and kept without a new check.

## Use it

Linux x86_64 with 4 cores. We used a machine with 32 GB of memory; the copied maps took 14 GB of disk. On a bare Ubuntu 24.04 also install `libgl1 libglx0 libgmp10`.

```bash
pip install -r requirements.txt
# VC3D build we used on PHerc0813 (e875441, 24 November 2026)
wget -O vc.AppImage https://github.com/ScrollPrize/villa/releases/download/vc3d-archive-latest-456975129/VC3D-e875441-2026-11-24-linux-x86_64.AppImage
chmod +x vc.AppImage && ./vc.AppImage --appimage-extract > /dev/null
printf '#!/bin/bash\nL=%s/squashfs-root/usr\nexec $L/lib/ld-linux-x86-64.so.2 --library-path $L/lib:/usr/lib/x86_64-linux-gnu $L/bin/vc_grow_seg_from_seed "$@"\n' "$PWD" > grow && chmod +x grow
export VC_GROW=$PWD/grow VC_SCROLL=PHerc0813 SEED=10500,4356,5544      # SEED: z,y,x of a point surely on the sheet

python tools/pilot/rounds.py prepare w 2600 1600 7800 7600 6600 13400   # copy the maps for a box: x0 y0 z0 x1 y1 z1
python tools/pilot/start_from.py surfaces/plain-growpatch w/meta w/start 2000 1000 7000 8000 7000 13500
python tools/pilot/rounds.py grow w w/start g1 5 13                     # up to 5 rounds of 13 generations -> w/g1/keep0, keep1, ...
python tools/pilot/check_surface.py w/g1/keep3 w/meta --seed 10500 4356 5544
python tools/pilot/side_view.py w/g1/keep3 view.npz --rows 74 --cols 74 --meta w/meta   # CT along a grid row and column
```

For another scroll, add its volume to the table at the top of `tools/pilot/grow_region.py`. It needs a published m7 surface map with normal grids. The voxel limits (20-voxel grid, 9.362 µm scans) may need changing.

### Repeat our runs

Growing is not exactly repeatable from run to run, so we include the surface after every step (`surfaces/steps`). r is the grid row, c the grid column.

```bash
CUT="python tools/pilot/cut_by_eye.py"; S=surfaces/steps
# plain GrowPatch, the starting point
python tools/pilot/grow_region.py --name plain --seed 5544 4356 10500 --half 2215 --generations 75 --rng-seed 7 --work plain-work

# sheet 1:  start -> grow -> cut -> grow -> last cut
python tools/pilot/rounds.py grow w $S/sheet1-1-start g1 5 13
$CUT $S/sheet1-2-grown w/cut1 --seed 10500 4356 5544 --cut 'r>=143' 'c>=122' '(r>=133)&(c>=62)' '(r<=51)&(c>=56)&(c<=61)' '(r<24)&(c<28)'
EXTRA='{"growth_directions":["up","left","upleft","upright","downleft"]}' python tools/pilot/rounds.py grow w $S/sheet1-3-cut g2 6 13
$CUT surfaces/sheet1-all-kept w/sheet1 --seed 10500 4356 5544 --cut '(r<60)&(c<78)' '(r<=60)&(c>=97)&(c<=102)' 'c>=163' 'r>=166' '(r>=150)&(c<42)' '(r>=160)&(c>=112)'

# sheet 2:  measure the gap -> start -> grow -> cut -> grow -> cut -> grow -> last cut
python tools/pilot/gap_map.py $S/sheet1-grid.npz w/meta w/gap.npz
python tools/pilot/across_start.py $S/sheet1-grid.npz $S/sheet1-gap.npz w/meta w/across-start
export SEED=10604,3492,5206
python tools/pilot/rounds.py grow w $S/sheet2-1-start a1 4 13
$CUT $S/sheet2-2-grown w/cut2 --seed 10604 3492 5206 --seams --cut '(r<=27)&(c<=61)' '(r>=17)&(r<=27)&(c<=71)' '(r>=78)&(c<=36)' '(r>=131)&(c>=88)' '(r>=118)&(c>=110)' '(r<36)&(c<42)' 'c<=7'
python tools/pilot/rounds.py grow w $S/sheet2-3-cut a2 5 12
$CUT $S/sheet2-4-grown w/cut3 --seed 10604 3492 5206 --seams --cut '(r<=37)&(c<=58)' '(r<=48)&(c>=37)&(c<=53)' '(r<40)&(c<=36)' '(r<46)&(c<20)' '(r>=97)&(c<=33)&(c>=21)' '(r>=113)&(c<=33)' 'r>=146' '(r>=141)&(c<94)' '(r>=113)&(r<126)&(c>=103)' '(r>=126)&(c>=109)' '(r<52)&(c>=101)' 'c<=2'
python tools/pilot/rounds.py grow w $S/sheet2-5-cut a3 3 10
$CUT surfaces/sheet2-all-kept w/sheet2 --seed 10604 3492 5206 --seams --cut '(r<25)&(c<=58)' '(r<36)&(c>=37)&(c<=53)' '(r<=32)&(c<=20)' '(r<=26)&(c<=36)' '(r>=84)&(c>=21)&(c<=34)' 'r>=133' '(r>=128)&(c<94)' '(r>=102)&(r<114)&(c>=103)' '(r>=113)&(c>=109)' '(r<40)&(c>=101)'
```

Figure 2 needs no tracer. It reads about 5 to 10 GB of the public scan into memory piece by piece and saves none of it (about 10 minutes on a small 2-core machine near the data):

```bash
V="python tools/pilot/surface_view.py"; D="--depths 2 3 4 5 6"
$V surfaces/plain-growpatch plain.npz --seed 10500 4356 5544 $D
$V surfaces/sheet1-all-kept sheet1.npz --seed 10500 4356 5544 $D
$V surfaces/sheet1-trusted sheet1-trusted.npz --seed 10500 4356 5544 $D
$V surfaces/sheet2-trusted sheet2.npz --seed 10604 3492 5206 $D
python tools/pilot/surface_figure.py figure2.png plain.npz sheet1.npz sheet1-trusted.npz sheet2.npz
```

What we tested in this release (26 December 2026): all five cuts, the gap measurement and the start of sheet 2 reproduce our files exactly, and `check_surface.py` gives the numbers in the first table. `start_from.py` differs from our start in 9 of 5,646 cells, because the tilt check was added later. `surface_view.py` (28 December) reads the scan afresh and gives the same areas. The steps that call the tracer were not run again: they are the scripts from the original runs with only their help text and argument check changed.

## What is in this folder

| | |
|---|---|
| `tools/pilot/` | `rounds.py` runs the rounds; `sheet_check.py` and `seams.py` are the checks; `check_surface.py` measures a finished surface; `cut_by_eye.py`, `side_view.py`, `gap_map.py`, `across_start.py`, `start_from.py` are the other steps; `same_slices.py` gives the data for Figure 1; `surface_view.py` and `surface_figure.py` make Figure 2; `grow_region.py` makes the plain surface and loads the data |
| `surfaces/` | both sheets, plain GrowPatch, and every step in between, with a short description |
| `bench/`, `tools/bench/`, `cloud/` | benchmark rules, choice, all scores, code, and the Kaggle notebook that ran it |

## What the surfaces were used for

We read both sheets with three public ink models (Reader V4; TRACE v3B × v8-in), after checking each time that they reproduce the known PHerc0306B letters. **No letters confirmed.** One group of marks on the second sheet looked letter-like in one model set; a last test with the pass rule fixed beforehand did not confirm it in the second set, while the known letters passed and blank papyrus and the back of a sheet gave nothing. This does not show that the sheets are blank. Three observations may save others time:
- **m7 traces run along the back of the sheet.** On these sheets the written face lies about 7 voxels further in; on the known PHerc0306B letters 2 to 3. Our first reading was 4 voxels off because of this.
- **Next to an open gap, these models light up whichever side faces the gap, written or not** (two sheets). "Bright on one side only" is not proof of ink there.
- **One model set alone can draw a letter-like row where no writing is expected.** Reader V4 did so on the back of our first sheet, over as many cutoffs as on the marks above. Requiring the same shapes from a second set removed it.

The ink pictures are not part of this release.

## Known weaknesses

- The gain is shown on one scroll, on two sheets next to an open gap: an easy place compared with pressed layers. It did not show up on PHerc0139.
- The automatic check uses m7, the same map the growth follows. Where m7 merges two sheets the check can pass a jump; that is why step 5 is by eye.
- Points accepted in an early round are kept without a new check (numbers above).
- The cuts by eye are not automatic, and were done by an AI assistant, not by a papyrus expert.

## What already exists

- **SurfNet and the recto local solver** (M. Nestorović, November award): correct or extend approved surfaces with a trained network or a CT solver. On the benchmark above, GrowPatch then SurfNet scores slightly higher than our method. Ours needs no training and no GPU, only VC3D and m7.
- **PHerc0358 first letters** (Deret, Wagret, Pommeret): follow one face of a sheet through a fold.
- **PHerc0826 search** (TAUIL-Abd-Elilah): surfaces grown along m7 at 150 sites, six more scrolls including PHerc0813, no text found.
- GrowPatch, VC3D and m7 are by the Vesuvius Challenge team.

We found no public tool with this same loop. We cannot rule out unpublished ones.

## Licence and credit

Code: MIT (`LICENSE`). Surfaces, figure and other files made from the scans: CC BY-NC 4.0 (`LICENSE-DATA.md`). `tools/seating.py` applies the seating score of neg-0/vesuvius-research (MIT). The code, the cuts by eye and this text were made with an AI assistant (Claude Code), directed by the author.

Scan data: Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. *Vesuvius Challenge - CT Scans of Herculaneum Papyri.* Vesuvius Challenge.
