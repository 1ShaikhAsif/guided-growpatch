"""Applies PROTOCOL-17 to the returned results.
  bench_review.py practice DIR          control and practice cases only; writes DIR/choice.json
  bench_review.py test DIR              opens the test scores; needs choice.json; writes DIR/verdict.json"""
import json, sys
from pathlib import Path
import numpy as np
OURS, ALL = ["V1", "V", "A", "AF"], ["G", "b", "c", "d", "V1", "V", "A", "AF"]
loc = lambda r: (r["surface"], r["location"]); beyond = lambda r: r["case"]["kind"] == "extend" or (r["case"]["kind"] == "context" and r["case"]["layout"] == "side")
kind = lambda r: "extension" if r["case"]["kind"] == "extend" else "known on one side" if beyond(r) else "hole" if r["case"]["kind"] == "fill" else "two sides or patches"
def table(rows, title):
    out = {}; print(f"\n{title}: {len(rows)} cases\n  method  cases  score  minus G  wrong sheet  failures  median error")
    for m in ALL:
        v = [(r["scores"][m], r["scores"]["G"]) for r in rows if m in r["scores"] and "G" in r["scores"]]
        if not v: continue
        s, g = (np.array([100 * x[i]["score"] for x in v]) for i in (0, 1)); w = np.array([100 * x[0]["wrong_sheet"] for x in v]); p = [x[0]["p50"] for x in v if x[0]["p50"] is not None]
        out[m] = dict(n=len(v), score=round(s.mean(), 2), minus_G=round((s - g).mean(), 2), wrong=round(w.mean(), 2), failures=int((w > 10).sum()), p50=round(float(np.mean(p)), 2) if p else None); o = out[m]; print(f"  {m:6s} {o['n']:6d} {o['score']:6.1f} {o['minus_G']:+8.2f} {o['wrong']:11.1f} {o['failures']:9d} {o['p50'] or 0:12.2f}")
    return out
def safer(rows):
    """Wrong-sheet share inside and outside the part a method vouches for, weighted by area."""
    out = {}
    for t, ms in (("V", ("G", "V")), ("A", ("G", "AF"))):
        for m in ms:
            f = {}
            for side in ("in", "out"):
                v = [r["scores"][m].get(f"{side}_{t}") for r in rows if m in r["scores"]]; v = [x for x in v if x]; n = sum(x["cells"] for x in v); f[side] = dict(share_wrong=round(100 * sum(x["wrong_sheet"] * x["cells"] for x in v) / n, 2) if n else None, cells=n)
            n = f["in"]["cells"] + f["out"]["cells"]; f["part_vouched_for"] = round(100 * f["in"]["cells"] / n, 1) if n else None; out[f"{m} by {t}"] = f; print(f"  {m} split by {t}: vouched for {f['part_vouched_for']}%, wrong inside {f['in']['share_wrong']}%, outside {f['out']['share_wrong']}%")
    return out
def interval(rows, m, draws=10000):
    v = [(loc(r), 100 * (r["scores"][m]["score"] - r["scores"]["G"]["score"])) for r in rows if m in r["scores"]]; L = sorted({l for l, _ in v}); by = [[x for l, x in v if l == q] for q in L]; g = np.random.default_rng(0); s = np.array([len(b) for b in by]), np.array([sum(b) for b in by]); i = g.integers(0, len(L), (draws, len(L))); d = s[1][i].sum(1) / s[0][i].sum(1)
    return dict(cases=len(v), locations=len(L), mean=round(float(np.mean([x for _, x in v])), 2), low=round(float(np.percentile(d, 2.5)), 2), high=round(float(np.percentile(d, 97.5)), 2))
def main():
    cmd, D = sys.argv[1], Path(sys.argv[2]); L = lambda n: json.loads((D / n).read_text()); st = L("state.json"); print("run:", st["end"], st.get("minutes"), "min; stages", st["stages"], "problems", len(st["problems"]))
    ctl = [abs(c["published"] - c["here"]) for c in L("control-plain-against-published.json")]; ok = bool(ctl) and float(np.mean(ctl)) <= 2; print(f"control: {len(ctl)} cases, mean difference {np.mean(ctl) if ctl else -1:.2f}, largest {max(ctl, default=-1):.2f} -> {'pass' if ok else 'FAIL'}")
    if cmd == "practice":
        rows = L("scores-practice.json"); t = table(rows, "practice"); s = safer(rows); have = [m for m in OURS if t.get(m, {}).get("n", 0) >= .9 * len(rows)]; best = max(have, key=lambda m: t[m]["minus_G"]); print("chosen on the practice cases:", best); (D / "choice.json").write_text(json.dumps(dict(chosen=best, practice=t, safer=s, control=ok), indent=1)); return
    c = L("choice.json"); rows = L("OPEN-LAST-scores-test.json"); main_, rest = [r for r in rows if beyond(r)], [r for r in rows if not beyond(r)]; out = dict(control=ok, chosen=c["chosen"], main=table(main_, "beyond an edge (main result)"), other=table(rest, "holes, two sides, patches") if rest else {}, kinds={k: table([r for r in rows if kind(r) == k], k) for k in sorted({kind(r) for r in rows})}, safer=safer(main_))
    m = c["chosen"]; i = interval(main_, m); out["interval"] = {x: interval(main_, x) for x in ALL[1:] if any(x in r["scores"] for r in main_)}; n = i["cases"]
    out["verdict"] = "no comparison: control failed" if not ok else f"no comparison: only {n} of 44 cases" if n < 40 else ("better" if i["low"] > 0 else "worse" if i["high"] < 0 else "no clear difference"); print("\nchosen", m, i, "->", out["verdict"]); (D / "verdict.json").write_text(json.dumps(out, indent=1))
main()
