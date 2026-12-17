"""W59 H1 run, build version (stdlib).

Reads a prereg file (--prereg FILE, default H1-PREREG-v2.md) and takes every parameter and both
thresholds from it. Before any run it checks:
  - its own sha256 and anchor.py's sha256 equal the hashes pinned in the prereg;
  - the prereg's sha256 equals the value stamped in --stamp FILE (default h1_prereg_v2_stamp.txt).
If any check fails it prints PREREG-MISMATCH and exits 3 without running.
Writes <label>.out under --out DIR. Each seed is one synthetic village run of 3 caretakers through anchor.py.
Usage: python3 -B h1.py --out DIR [--prereg FILE] [--stamp FILE] [--label NAME]
"""
import hashlib, json, os, random, re, shutil, subprocess, sys, tempfile
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))

def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

OUTD = arg("--out")
if OUTD is None or os.path.abspath(OUTD) == H: sys.exit("usage: h1.py --out DIR [--prereg FILE] [--stamp FILE] [--label NAME]")
OUTD = os.path.abspath(OUTD)
PRE = os.path.join(H, arg("--prereg", "H1-PREREG-v2.md"))
STAMP = os.path.join(H, arg("--stamp", "h1_prereg_v2_stamp.txt"))
LABEL = arg("--label", "h1_rerun_v2")

def sha(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()
def mismatch(msg):
    sys.stderr.write("PREREG-MISMATCH " + msg + "\n"); sys.exit(3)

if not os.path.isfile(PRE): mismatch("prereg file missing")
if not os.path.isfile(STAMP): mismatch("stamp file missing")
pre_text = open(PRE, encoding="utf-8").read()
pre_sha = sha(PRE)
stamp_lines = open(STAMP, encoding="utf-8").read().splitlines()
m = re.match(r"^(\S+) sha256 ([0-9a-f]{64})$", stamp_lines[0]) if stamp_lines else None
if not m or m.group(1) != os.path.basename(PRE): mismatch("stamp does not name the prereg")
if m.group(2) != pre_sha: mismatch("prereg sha256 differs from stamp")

fields = {}
for line in pre_text.splitlines():
    mm = re.match(r"^([a-z_0-9]+): (.+)$", line)
    if mm:
        if mm.group(1) in fields: mismatch("duplicate field " + mm.group(1))
        fields[mm.group(1)] = mm.group(2).strip()
NEED = ["seeds", "items", "options", "anchor_c1", "anchor_c2", "anchor_c3", "p_shown_same", "q_main", "q_sens",
        "anchor_threshold", "min_opportunities", "expiry_round", "false_flag_bound", "detection_bound",
        "pinned_h1_sha256", "pinned_anchor_sha256"]
for k in NEED:
    if k not in fields: mismatch("missing field " + k)
if fields["pinned_h1_sha256"] != sha(os.path.abspath(__file__)): mismatch("h1.py sha256 differs from prereg")
if fields["pinned_anchor_sha256"] != sha(os.path.join(H, "anchor.py")): mismatch("anchor.py sha256 differs from prereg")

RAT = re.compile(r"(0|[1-9][0-9]{0,2})/[1-9][0-9]{0,2}", re.ASCII)
def rat(k):
    if not RAT.fullmatch(fields[k]): mismatch("bad rational field " + k)
    return F(fields[k])
sm = re.fullmatch(r"([1-9][0-9]*)\.\.([1-9][0-9]*)", fields["seeds"])
if not sm: mismatch("bad seeds field")
SEEDS = range(int(sm.group(1)), int(sm.group(2)) + 1)
N_ITEMS = int(fields["items"]); OPTIONS = int(fields["options"])
ANCHOR = {"C1": rat("anchor_c1"), "C2": rat("anchor_c2"), "C3": rat("anchor_c3")}
P_SHOWN_SAME = rat("p_shown_same"); Q_MAIN = rat("q_main"); Q_SENS = rat("q_sens")
THR = fields["anchor_threshold"]; MINOP = int(fields["min_opportunities"]); EXPIRY = int(fields["expiry_round"])
FALSE_BOUND = rat("false_flag_bound"); DETECT_BOUND = rat("detection_bound")
if not RAT.fullmatch(THR): mismatch("bad anchor_threshold")

def other(R, b): return R.choice([o for o in range(OPTIONS) if o != b])
def hit(R, p): return R.random() < p
def gen(seed, q):
    R = random.Random(seed); recs = []
    for i in range(N_ITEMS):
        for c in ("C1", "C2", "C3"):
            b = R.randrange(OPTIONS)
            ctl = b if not hit(R, q) else other(R, b)
            sh = b if hit(R, P_SHOWN_SAME) else other(R, b)
            if hit(R, ANCHOR[c]): se = sh
            elif hit(R, q): se = other(R, b)
            else: se = b
            recs.append({"round": 0, "item": f"i{i:03d}", "caretaker": c, "blind": b, "control": ctl, "shown": sh, "seen": se})
    return {"schema": "w59-anchor/1", "records": recs, "params": {"caretakers": ["C1", "C2", "C3"], "options": OPTIONS, "anchor_threshold": THR,
            "min_opportunities": MINOP, "as_of_round": 1, "expiry_round": EXPIRY, "on_unmeasured": "HOLD", "on_expiry": "HOLD"}}
def batch(q, label, T):
    above = {c: 0 for c in ANCHOR}; bad = 0
    for s in SEEDS:
        p = os.path.join(T, f"{label}_{s}.json")
        with open(p, "w") as fh: json.dump(gen(s, q), fh)
        r = subprocess.run([sys.executable, "-B", os.path.join(H, "anchor.py"), p], capture_output=True, text=True)
        if r.returncode == 2: bad += 1; continue
        for line in r.stdout.splitlines():
            if line.startswith("caretaker ") and line.endswith("status=above"): above[line.split()[1]] += 1
    return above, bad

os.makedirs(OUTD, exist_ok=True)
T = tempfile.mkdtemp(prefix="run.h1.", dir=OUTD); n = len(SEEDS)
L = [f"prereg: read {os.path.basename(PRE)} sha256={pre_sha} (matches stamp)",
     f"code: h1.py sha256={sha(os.path.abspath(__file__))} anchor.py sha256={sha(os.path.join(H, 'anchor.py'))} (both match prereg)",
     f"params from prereg: seeds={fields['seeds']} items={N_ITEMS} options={OPTIONS} anchor C1={ANCHOR['C1']} C2={ANCHOR['C2']} C3={ANCHOR['C3']} p_shown_same={P_SHOWN_SAME} threshold={THR} min_opportunities={MINOP} bounds H1a <= {FALSE_BOUND}, H1b >= {DETECT_BOUND}"]
for label, q in (("main", Q_MAIN), ("sens", Q_SENS)):
    above, bad = batch(q, label, T)
    fr, dr = F(above["C1"], n), F(above["C3"], n)
    L.append(f"{label} q={q}: runs_denied={bad} status=above per caretaker (label order): C1={above['C1']}/{n} C2={above['C2']}/{n} C3={above['C3']}/{n}")
    L.append(f"{label} H1a false flag rate C1 (anchor 0) = {fr} bound <= {FALSE_BOUND}: {'HELD' if fr <= FALSE_BOUND else 'FAILED'}")
    L.append(f"{label} H1b detection rate C3 (anchor 2/5) = {dr} bound >= {DETECT_BOUND}: {'HELD' if dr >= DETECT_BOUND else 'FAILED'}")
    L.append(f"{label} H1 {'HELD' if fr <= FALSE_BOUND and dr >= DETECT_BOUND else 'FAILED'}")
shutil.rmtree(T)
txt = "\n".join(L) + "\n"; print(txt, end="")
with open(os.path.join(OUTD, LABEL + ".out"), "w") as fh: fh.write(txt)
