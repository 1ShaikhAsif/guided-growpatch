# Our tracing methods on the public SurfNet benchmark. Fixed 2026-12-25, before any run. PRIVATE

Benchmark: nestorvfx/RectoLocalScrollSolvers (MIT), commit 54435f4, PHerc0139 w056-w059, their cases, their plain GrowPatch call, their scorer. Their VC3D build (e5707e4). Kaggle processor only.
Our code: `tools/bench/guided_bench.py`. The truth is used only for scoring; our methods get the known cells, the area, m7 and its direction grids.

**Known before the run (tested here on w054 and w055, not in the benchmark).** The correct sheets lie on m7 (middle off by about half a voxel), so no depth correction is used. But m7 is patchy here: our map check accepts 75%, 81% and 4% of a *correct* sheet at three places, and in one of them kept 38% of a simulated slip. So method A, which worked on PHerc0813, may well lose here. That is why V was added.

**Methods**
- G: plain GrowPatch (their own code). b, c, d: the same with three other weight settings.
- V1: per place, the position most of the four settings agree on (2.5 voxels). No new growth.
- V: keep what at least 3 of 4 agree on and is joined to the known part, grow again from there, up to 3 rounds; the rest as V1.
- A: guided tracing as in the December draft (keep the setting with most area on m7, cut, grow again, up to 3 rounds); cut parts are bridged. Differences from PHerc0813: no cutting by eye, growth stays inside the case's grid, and the kept part must touch the known strip.
- AF: A, with cut parts taken from G.

**Cases**
- Practice: w050-w053, 26 cases (extensions of 3.8, 7.6 and 15.2 mm, and areas known on one side). Only these may be used for choices.
- Test: the benchmark's 44 cases beyond an edge (28 extensions, 16 known on one side). This is what our tool is for, so it is the main result.
- Other: its 36 holes, two-sided and patch cases, if time allows. Reported too.

**Rules**
1. Control: G here must match the published G: mean absolute difference at most 2 points over the test cases. If not, no comparison is made.
2. Choice: among V1, V, A, AF the one with the best mean score on the practice cases. This is written down before the file `OPEN-LAST-scores-test.json` is opened.
3. Result: chosen method minus G on the 44 test cases, mean of the paired differences, 95% interval from resampling the locations (sheet and location, 10000 draws, seed 0). "Better" only if the whole interval is above 0; "worse" only if it is below 0; otherwise "no clear difference".
4. Also reported whatever comes out: every method on every set, failures (more than 10% of the area on the wrong sheet), and seconds. Our methods use at least 4 times the computing of G; this is said next to the score.
5. Second question: is the part a method vouches for safer? Share on the wrong sheet inside and outside the agreed part (V) and the on-map part (A), for G and for the method itself.
6. If the practice cases show that settings should change (TOL, NEED, rounds), that may be done with practice cases only and before the test file is opened, and is written down. After it is opened, nothing is changed for the December entry; later ideas are marked as made after seeing the test.
7. No case is left out. A case where a method gives nothing counts with its bridged surface. Cases not reached in time are listed; if a method misses more than 4 of the 44, its test mean is not compared.
