"""W60 H1 run (stdlib, exact Fractions). Reads H1-PREREG.md first and prints its sha256; parameters must match it.
Pilot (seed 762603805) estimates per-setting recovery rates; gate.py turns them into predicted P(HELD) for the rule
"at least 4 of 5 settings recovered"; the main run (fresh seed 567537668) measures the HELD frequency over 200
replications per arm. Writes h1.out and h1_gate_input.json under --out DIR."""
import hashlib, json, os, random, re, subprocess, sys
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H: sys.exit("usage: h1.py --out DIR")
SEED_PILOT, SEED_MAIN = 762603805, 567537668
GAP_FULL, GAP_HALF, NOISE, TERMS = 18, 9, 10, 4
SETTINGS, LO, PILOT, REPS, TOL = 5, 4, 400, 200, F(1, 20)

def trial(r, gap):
    eff = [gap * g for g in range(4)]; r.shuffle(eff)
    est = [e + sum(r.randint(-NOISE, NOISE) for _ in range(TERMS)) for e in eff]
    top = max(range(4), key=lambda i: eff[i]); mx = max(est)
    return est.count(mx) == 1 and est[top] == mx
def dec(x):
    q = (x.numerator * 2 * 10 ** 6 + x.denominator) // (2 * x.denominator)   # round half up, exact integers
    return f"{q // 10 ** 6}.{q % 10 ** 6:06d}"
def main():
    pre = open(os.path.join(H, "H1-PREREG.md"), "rb").read()
    out = [f"prereg: read H1-PREREG.md sha256={hashlib.sha256(pre).hexdigest()}",
           f"params: seed_pilot={SEED_PILOT} seed_main={SEED_MAIN} gap_full={GAP_FULL} gap_half={GAP_HALF} noise=sum of {TERMS} uniform ints in [-{NOISE},{NOISE}] settings={SETTINGS} rule=at least {LO} of {SETTINGS} pilot={PILOT} per arm reps={REPS} per arm tol={TOL}"]
    rp = random.Random(SEED_PILOT)
    cw = sum(trial(rp, GAP_FULL) for _ in range(PILOT)); ch = sum(trial(rp, GAP_HALF) for _ in range(PILOT))
    out.append(f"pilot: full {cw}/{PILOT} half {ch}/{PILOT} (unit recovery rates)")
    gin = {"schema": "w60-gate/1",
           "params": {"seed": SEED_MAIN, "used_seeds": [20261217, 51720361, 8112026, SEED_PILOT], "certain_ceiling": "19/20",
                      "power_floor": "1/2", "chance_ceiling": "1/20", "separation_floor": "1/5", "as_of_step": 0,
                      "expiry_step": 1, "on_unmeasured": "HOLD", "on_expiry": "ESCALATE"},
           "hypotheses": [{"id": "Hrec", "units": SETTINGS, "lo": LO, "hi": SETTINGS, "working": f"{cw}/{PILOT}",
                           "half": f"{ch}/{PILOT}", "chance": "1/4"}]}
    gp = os.path.join(OUTD, "h1_gate_input.json"); open(gp, "w").write(json.dumps(gin, indent=1) + "\n")
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "gate.py"), gp], capture_output=True, text=True)
    if r.returncode == 2: sys.exit("gate DENY: " + r.stderr.strip())
    line = next(l for l in r.stdout.splitlines() if l.startswith("hyp Hrec "))
    pw = F(re.search(r" working=(\d+/\d+)~", line).group(1)); ph = F(re.search(r" half=(\d+/\d+)~", line).group(1))
    out.append(f"gate on pilot rates: {r.stdout.splitlines()[0]} | {line}")
    rm = random.Random(SEED_MAIN); res = {}
    for arm, gap in (("full", GAP_FULL), ("half", GAP_HALF)):
        res[arm] = sum(sum(trial(rm, gap) for _ in range(SETTINGS)) >= LO for _ in range(REPS))
    rows = (("H1a", "full", pw), ("H1b", "half", ph)); held = []
    for hid, arm, pred in rows:
        f = F(res[arm], REPS); ok = abs(f - pred) <= TOL; held.append(ok)
        out.append(f"main {hid} arm={arm} observed HELD frequency={res[arm]}/{REPS} predicted={pred} (~{dec(pred)}) |diff|={abs(f - pred)} (~{dec(abs(f - pred))}) bound <= {TOL}: {'HELD' if ok else 'FAILED'}")
    out.append(f"H1 {'HELD' if all(held) else 'FAILED'}")
    open(os.path.join(OUTD, "h1.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
main()
