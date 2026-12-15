"""W58 R3 H3 (stdlib). Reads ../H3-PREREG.md first and prints its sha256; parameters below must match H3-PREREG.md.
Generator is independent of the decision rule: retirements are random per active rule per week, ignoring cite history."""
import hashlib, json, os, random, shutil, subprocess, sys, tempfile
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); PACK = os.path.dirname(H)
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H or OUTD.startswith(H + os.sep): sys.exit("usage: h3.py --out DIR (not raw/ or inside it)")
PRE = os.path.join(PACK, "H3-PREREG.md")
pre_sha = hashlib.sha256(open(PRE, "rb").read()).hexdigest()
WK = 12; INIT = 6; P_CITE = 0.6; P_CITE_SENS = 0.5; P_ADD = 0.5; P_RETIRE = 0.1
SEEDS = list(range(1, 201)); BOUND = F(1, 10)
def gen(seed, p_cite):
    R = random.Random(seed); ev = []; act = []; n = 0
    def add(w):
        nonlocal n
        n += 1; r = f"v{n}"; act.append(r); ev.append({"week": w, "kind": "add", "rule": r, "caretaker": f"C{(n - 1) % 3 + 1}"})
    for _ in range(INIT): add(0)
    for r in list(act):
        if R.random() < p_cite: ev.append({"week": 0, "kind": "cite", "rule": r, "caretaker": "C1"})
    for w in range(1, WK):
        for r in list(act):
            if R.random() < p_cite: ev.append({"week": w, "kind": "cite", "rule": r, "caretaker": f"C{R.randrange(1, 4)}"})
        if R.random() < P_ADD: add(w)
        for r in list(act):
            if R.random() < P_RETIRE:
                ev.append({"week": w, "kind": "retire", "rule": r, "caretaker": "C2"}); act.remove(r)
    if not ev: ev = [{"week": 0, "kind": "add", "rule": "v0", "caretaker": "C1"}]
    return {"schema": "w58-rulebook/1", "events": ev, "params": {"caretakers": ["C1", "C2", "C3"], "as_of_week": WK, "expiry_week": 60, "dead_weeks": 2,
            "dead_threshold": "1/3", "monotone_k": 3, "sunset": "off", "on_unmeasured": "HOLD", "on_expiry": "HOLD"}}
def batch(p_cite, label, T):
    esc = 0; tally = {}
    for s in SEEDS:
        p = os.path.join(T, f"{label}_{s}.json"); json.dump(gen(s, p_cite), open(p, "w"))
        r = subprocess.run([sys.executable, "-B", os.path.join(H, "proto.py"), p], capture_output=True, text=True)
        first = (r.stdout.splitlines() or [r.stderr.strip()])[0]
        tally[first] = tally.get(first, 0) + 1; esc += first.startswith("ESCALATE") or r.returncode == 2
    return esc, tally
T = tempfile.mkdtemp(prefix="w58h3-", dir=OUTD)
lines = [f"prereg: read H3-PREREG.md sha256={pre_sha}",
         f"params: weeks={WK} init_rules={INIT} p_cite={P_CITE} p_add={P_ADD} p_retire={P_RETIRE} seeds=1..{len(SEEDS)} n={len(SEEDS)} bound={BOUND}"]
res = {}
for label, pc in (("main", P_CITE), ("sens", P_CITE_SENS)):
    esc, tally = batch(pc, label, T); rate = F(esc, len(SEEDS)); res[label] = (esc, rate)
    lines.append(f"{label} p_cite={pc}: " + ", ".join(f"{k}={v}" for k, v in sorted(tally.items())))
    lines.append(f"{label} false ESCALATE rate = {esc}/{len(SEEDS)} = {rate}; bound {BOUND}; {'HELD' if rate <= BOUND else 'FAILED'}")
shutil.rmtree(T)
txt = "\n".join(lines) + "\n"; print(txt, end="")
open(os.path.join(OUTD, "h3.out"), "w").write(txt)
