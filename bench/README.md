# Benchmark run

Private Kaggle session, processor only, 25-26 December 2026, 10.3 hours. Tracer: VC3D e5707e4. Benchmark: nestorvfx/RectoLocalScrollSolvers, commit 54435f4 (MIT).

- `PROTOCOL-17.md`: the rules, written before the run; `PROTOCOL-17.sha256`: hashes of the rules and code (only the folder paths were changed for this release). The rules and the choice still say "PRIVATE", as they did then.
- `CHOICE-17.md`: which method we chose and why, written before the test scores were opened.
- `results/`: the unedited scores and log. `choice.json` and `verdict.json` come from `python tools/bench/bench_review.py practice bench/results` and then `test bench/results`.
- To run it again: import `cloud/vesuvius_benchmark_kaggle.ipynb` on Kaggle (no GPU, internet on, 8 to 10 hours).

Methods: G plain GrowPatch; b, c, d the same with other weights; V1 vote of the four; **V vote, then grow again (chosen)**; A guided by the m7 map; AF the same with cut parts filled from G.

| Method, 44 test cases | Score | Minus G, 95% interval | On the wrong sheet | Failures | Growing time |
|---|---:|---:|---:|---:|---:|
| G | 83.6 | | 6.0% | 10 | 1x |
| **V** | **84.1** | **+0.5 (-1.0 to +1.5)** | 6.0% | 8 | 5.1x |
| V1 | 83.8 | +0.2 (-0.4 to +0.5) | 6.2% | 8 | 3.8x |
| A | 83.6 | 0.0 (-2.1 to +1.5) | 7.0% | 13 | 5.5x |
| AF | 83.7 | +0.1 (-1.8 to +1.5) | 6.7% | 10 | 5.5x |
| b / c / d | 83.2 / 83.1 / 82.2 | -0.4 / -0.5 / -1.4, none clear | 6.4 / 7.2 / 8.2% | 8 / 10 / 14 | about 1x |

Practice cases (26), minus G: V +1.4, V1 +0.6, AF -2.6, A -4.5. Intervals come from 12 places, so a true difference of about one point could not be seen. The surfaces of the benchmark run (31 MB) are not in this folder.
