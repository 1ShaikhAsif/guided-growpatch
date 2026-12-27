"""Runs the whole benchmark on Kaggle's processor (no graphics card). Standard library only; the work is done by the benchmark's own python.
Order: set up, build the cases, one small case as a self-check, plain GrowPatch on everything, then our methods: practice sheets, the 44 test cases beyond an edge, the other 36."""
import json, os, re, shutil, subprocess, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
E = os.environ; T0 = time.time(); HOURS = float(E.get("BM_HOURS", 9.5)); UNTIL = T0 + HOURS * 3600
HERE, WORK, SHOW = Path(__file__).resolve().parent, Path(E.get("BM_WORK", "/tmp/bench")), Path(E.get("BM_SHOW", "/kaggle/working")); REPO = Path(E.get("BM_REPO", WORK / "repo")); OUT = WORK / "out"; N = int(E.get("BM_JOBS", os.cpu_count() or 4))
COMMIT, URL = "54435f432b755469c4214105037507f667dd18f9", "https://github.com/nestorvfx/RectoLocalScrollSolvers.git"; PY = E.get("BM_PY", str(REPO / ".venv/bin/python")); APP = E.get("BM_APP", str(WORK / "vc3d/squashfs-root/AppRun")); GRIDS = WORK / "grids"
ENV = {**E, "PATH": f"{Path.home()}/.local/bin:" + E["PATH"], "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}; QUICK = "0139_w059__04_extend_side_k40_s40__L0"; lock = threading.Lock(); state = {"hours": HOURS, "commit": COMMIT, "problems": [], "stages": {}}
LOG = open(SHOW / "bench-log.txt", "a", buffering=1)


def say(*a):
    s = f"[{(time.time()-T0)/60:6.1f} min] " + " ".join(map(str, a))
    with lock: print(s, flush=True); LOG.write(s + "\n")
def trouble(s): state["problems"].append(s[:1500]); say("PROBLEM:", s[:1500])
def run(cmd, what, timeout=3600, cwd=None, need=True):
    t = time.time()
    try: r = subprocess.run(list(map(str, cmd)), capture_output=True, text=True, timeout=timeout, cwd=cwd, env=ENV); out, code = (r.stdout + r.stderr)[-3000:], r.returncode
    except subprocess.TimeoutExpired: out, code = f"no end after {timeout} s", 99
    LOG.write(f"--- {what} ({code}, {time.time()-t:.0f} s)\n{out}\n")
    if code and need: raise RuntimeError(f"{what} failed ({code}): {out[-1200:]}")
    return code, out


def setup():
    if not E.get("BM_REPO"):
        run(["git", "clone", "-q", URL, REPO], "download the benchmark"); run(["git", "checkout", "-q", COMMIT], "pin the version", cwd=REPO); run(["bash", "setup.sh", "--no-gpu"], "install the benchmark", 2400, REPO); say("benchmark installed")
    if not E.get("BM_APP"): run(["bash", REPO / "benchmark/vc3d_setup.sh", WORK / "vc3d"], "install VC3D", 2400); assert Path(APP).exists(), "VC3D is missing"; say("VC3D installed")


SETS = {"main": ["--config", str(REPO / "benchmark/cases.yaml")], "ctx": ["--config", str(REPO / "benchmark/cases_ctx64.yaml")], "dev": ["--config", str(HERE / "dev.yaml")]}
def data():
    """The cases (three sets at once) and the direction grids of the scroll."""
    def cases(s): run([PY, "bench.py", "cases", "--work", WORK / s, *SETS[s]], f"build the {s} cases", 5400, REPO / "benchmark"); say(f"{s} cases built:", len(list((WORK / s / "cases").iterdir())))
    def grids():
        if E.get("BM_REPO"): return
        y = (REPO / "benchmark/cases.yaml").read_text(); p = re.search(r"normal_grids: (\S+)", y).group(1); b = re.search(r"bucket: (\S+)", y).group(1); d = GRIDS / Path(p).name; d.mkdir(parents=True, exist_ok=True)
        for t in range(3):
            code, _ = run(["s5cmd", "--no-sign-request", "sync", f"{b}/{p}/*", f"{d}/"], "copy the direction grids", 3600, need=t == 2)
            if not code: break
        n = sum(len(f) for _, _, f in os.walk(d)); assert n > 30000, f"only {n} direction grids"; say("direction grids ready:", n, "files; free disk", shutil.disk_usage(WORK).free // 10**9, "GB")
    with ThreadPoolExecutor(4) as ex: [f.result() for f in [ex.submit(grids)] + [ex.submit(cases, s) for s in SETS]]


def lists():
    """Practice cases, the 44 beyond an edge, the other 36; the biggest first so that no processor waits at the end."""
    pub = json.loads((REPO / "docs/results/ways.json").read_text()); sub = [l.split() for l in (REPO / "docs/results/subset80.txt").read_text().splitlines() if l.strip() and l[0] != "#"]; sec = lambda n: pub[n]["methods"]["G"]["seconds"] or 0
    beyond = lambda c: c["kind"] == "extend" or (c["kind"] == "context" and c["layout"] == "side"); test = sorted([(s, n) for s, n in sub if beyond(pub[n]["case"]["case"])], key=lambda t: -sec(t[1])); rest = sorted([(s, n) for s, n in sub if not beyond(pub[n]["case"]["case"])], key=lambda t: -sec(t[1]))
    dev = [("dev", d.name) for d in sorted((WORK / "dev/cases").iterdir()) if "_s320" not in d.name or (d.name.endswith("L0") and ("w050" in d.name or "w052" in d.name))]; dev.sort(key=lambda t: -int(re.search(r"_s(\d+)__", t[1]).group(1)))
    miss = [n for s, n in test + rest if not (WORK / s / "cases" / n / "case.json").exists()]; assert not miss, f"cases not built as published: {miss[:5]}"; return dev, test, rest, pub


def plain(s, n):
    """Plain GrowPatch through their own bench.py; one more try if it gave nothing."""
    g = OUT / n / "G.json"
    for _ in range(2):
        if g.exists() and json.loads(g.read_text())["ok"]: return True
        if time.time() > UNTIL: return False
        g.unlink(missing_ok=True); run([PY, "bench.py", "growpatch", "--work", WORK / s, "--out", OUT, "--apprun", APP, "--threads", 1, "--data", GRIDS, "--only", n], f"plain {n}", 4000, REPO / "benchmark", need=False)
    return g.exists()
def ours(s, n, guided=False):
    if not (OUT / n / "G.json").exists() or time.time() > UNTIL: return False
    code, out = run([PY, HERE / "guided_bench.py", "case", "--repo", REPO, "--work", WORK / s, "--out", OUT, "--apprun", APP, "--name", n, "--m7_cache", WORK / "m7cache", "--until", UNTIL + 1200, *(["--guided"] if guided else []), *E.get("BM_EXTRA", "").split()], f"ours {n}", 14400, need=False)
    if code not in (0, 3): trouble(f"{n}: {out[-700:]}")
    return code == 0
def stage(name, f, jobs, **k):
    if not jobs or time.time() > UNTIL: say(name, "skipped: time limit" if jobs else "nothing to do"); state["stages"][name] = [0, len(jobs)]; return
    say(name, len(jobs), "cases"); done = [0]
    def one(j):
        try: ok = f(*j, **k)
        except Exception as e: ok = False; trouble(f"{name} {j[1]}: {e!r}")
        done[0] += 1; (done[0] % 8 == 0 or done[0] == len(jobs)) and say("  ", name, done[0], "of", len(jobs)); return bool(ok)
    with ThreadPoolExecutor(N) as ex: good = sum(ex.map(one, jobs))
    state["stages"][name] = [good, len(jobs)]; say(name, "finished:", good, "of", len(jobs)); collect()


KNOWN = {}
def collect():
    """Everything so far into the zip. Practice and test scores in separate files; the test file is to be opened last."""
    rows = {"dev": [], "test": []}
    for f in sorted(OUT.glob("*/ours.json")): rows["dev" if (WORK / "dev/cases" / f.parent.name).exists() else "test"].append(json.loads(f.read_text()))
    plain_ = {f.parent.name: json.loads(f.read_text()) for f in sorted(OUT.glob("*/G.json"))}; ctl = [dict(name=r["name"], published=KNOWN[r["name"]], here=round(100 * r["scores"]["G"]["score"], 2)) for r in rows["test"] if r["name"] in KNOWN and "G" in r["scores"]]
    state["minutes"] = round((time.time() - T0) / 60, 1); tmp = SHOW / "part.zip"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in (("state.json", state), ("control-plain-against-published.json", ctl), ("scores-practice.json", rows["dev"]), ("OPEN-LAST-scores-test.json", rows["test"]), ("plain-runs.json", plain_)): z.writestr(n, json.dumps(d, indent=1))
        for f in sorted(OUT.glob("*/ours.npz")): z.write(f, f"surfaces/{f.parent.name}.npz")
        LOG.flush(); z.write(SHOW / "bench-log.txt", "bench-log.txt")
    tmp.replace(SHOW / "vesuvius_benchmark_results.zip"); return ctl


def main():
    WORK.mkdir(parents=True, exist_ok=True); OUT.mkdir(exist_ok=True); say("processors", os.cpu_count(), "free disk", shutil.disk_usage(WORK).free // 10**9, "GB"); setup(); data(); dev, test, rest, pub = lists(); KNOWN.update({n: r["methods"]["G"]["score"] for n, r in pub.items()}); say("cases: practice", len(dev), "test", len(test), "other", len(rest))
    q = next((j for j in test + rest if j[1] == QUICK), test[-1]); say("self-check on one small case:", q[1]); assert plain(*q) and json.loads((OUT / q[1] / "G.json").read_text())["ok"], "plain GrowPatch does not run here"
    assert ours(*q, guided=True), "our methods do not run here"; c = collect(); say("plain GrowPatch on that case: published", c[0]["published"], "here", c[0]["here"]); assert abs(c[0]["published"] - c[0]["here"]) < 5, "plain GrowPatch does not give the published score"
    stage("plain GrowPatch", plain, test + dev + rest); stage("our methods, practice sheets", ours, dev, guided=True); stage("our methods, test cases", ours, test)
    c = [abs(x["published"] - x["here"]) for x in collect()]; c and say(f"control: plain GrowPatch against published, {len(c)} cases, mean difference {sum(c)/len(c):.2f} points")
    stage("map-guided method, test cases", ours, test, guided=True); stage("our methods, other cases", ours, rest)


if __name__ == "__main__":
    try: main(); state["end"] = "complete"
    except BaseException as e: state["end"] = f"stopped: {e!r}"[:2000]; trouble(state["end"])
    try: collect()
    except Exception as e:
        trouble(f"packing: {e!r}")
        with zipfile.ZipFile(SHOW / "vesuvius_benchmark_results.zip", "w") as z: z.writestr("state.json", json.dumps(state)); z.write(SHOW / "bench-log.txt", "bench-log.txt")
    say("Finished:", state["end"], "- send back vesuvius_benchmark_results.zip")
