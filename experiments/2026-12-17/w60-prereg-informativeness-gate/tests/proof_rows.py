"""W60 build proof-row tests (stdlib only). Checks the build against the research prototype copies in work/.
Usage: python3 -I -B tests/proof_rows.py --out DIR [--mutants] [--ork-record FILE]
--out must be a new empty folder outside the experiment folder and outside work/. Every sub-run uses python3 -I -B.
All scratch files go under --out and are removed at the end. Writes DIR/proof_rows.out only while running; the summary goes to stdout.
Rows: DONE-WHEN X01-X09, R5 X10-X13 and X15-X20, Y01-Y05 (X14 not applicable). Mutant rows X05 and Y03 run only with --mutants.
These are conformance checks of the test suite. They are not the post-receipt build run and record no build results in the experiment folder."""
import hashlib, json, os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))   # experiment folder
W = os.path.join(H, "work")
def usage(msg):
    sys.stderr.write(f"usage: proof_rows.py --out DIR [--mutants] [--ork-record FILE] ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
MUT = "--mutants" in args
if MUT: args.remove("--mutants")
ORK = None
if "--ork-record" in args:
    i = args.index("--ork-record")
    if i + 1 >= len(args): usage("--ork-record needs one value")
    ORK = os.path.realpath(args[i + 1]); del args[i:i + 2]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out"); rest = args[:i] + args[i + 2:]
if i + 1 >= len(args) or rest: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): usage("--out must be outside the experiment folder")
if OUTD == W or OUTD.startswith(W + os.sep): usage("--out must be outside work/")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
os.makedirs(OUTD, exist_ok=True)
PY = [sys.executable, "-I", "-B"]
RESULTS = []
_n = [0]
def scratch(name):
    _n[0] += 1
    d = os.path.join(OUTD, f"s{_n[0]:03d}_{name}"); os.makedirs(d); return d
def run(argv, cwd=None):
    p = subprocess.run(PY + argv, capture_output=True, cwd=cwd)
    return p.returncode, p.stdout, p.stderr
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
def record(row, ok, detail):
    RESULTS.append((row, ok, detail)); print(f"{row}: {'ok' if ok else 'NOT OK'} {detail}", flush=True)
def gate_out(tool, fx):
    rc, o, e = run([tool, fx]); return rc, (e if rc == 2 else o)
def pinned_path(pdir, b):
    for ext in (".out", ".err"):
        p = os.path.join(pdir, b + ext)
        if os.path.exists(p) and not (ext == ".out" and os.path.getsize(p) == 0 and os.path.exists(os.path.join(pdir, b + ".err")) and os.path.getsize(os.path.join(pdir, b + ".err")) > 0):
            return p
    return None
def stem(f):
    return f[:-4] if f.endswith((".out", ".err")) else f

# ---------- X01
ok = 0; names = sorted(f for f in os.listdir(os.path.join(W, "pinned_v4")) if f.startswith("v2s"))
for f in names:
    b = stem(f); rc, got = gate_out(os.path.join(W, "twostage_v4.py"), os.path.join(W, "fixtures_v4", b + ".json"))
    p4 = open(os.path.join(W, "pinned_v4", f), "rb").read(); p3 = open(os.path.join(W, "pinned_v3", b + ".out"), "rb").read()
    ok += (got == p4 and p4 == p3)
record("X01", ok == len(names) == 9, f"{ok}/{len(names)} (expected 9)")

# ---------- X02
cases = ["c1_working_pilot_ne_main", "c2_half_pilot_ne_working_pilot", "c3_chance_main_ne_working_main", "c4_half_main_ne_working_plus_delta",
         "c5_chance_pilot_ne_quarter", "c6_half_null_chance_pilot_break", "n1_working_null", "n2_chance_null", "n3_working_and_chance_null"]
ok = 0
for c in cases:
    rc, o, e = run([os.path.join(W, "twostage_v4.py"), os.path.join(W, "fixtures_v4", c + ".json")])
    ok += (rc == 2 and o == b"" and e.startswith(b"DENY scenario_mismatch: T") and b"Traceback" not in e)
record("X02", ok == 9, f"{ok}/9 DENY scenario_mismatch")

# ---------- X03
exp3 = {"iv1_point_as_interval": "HEALTHY informative", "iv2_wide_unstable": "ESCALATE rounding_unstable", "iv3_high_end_half_break": "DENY scenario_mismatch: T",
        "iv4_low_end_working_break": "DENY scenario_mismatch: T", "iv5_reversed": "DENY domain_error: T", "iv6_chance_pilot_interval": "DENY scenario_mismatch: T",
        "iv7_half_not_shifted": "DENY scenario_mismatch: T", "iv8_bad_syntax": "DENY bad_rational: hypotheses[0].working.pilot"}
ok = 0
for c, want in exp3.items():
    rc, o, e = run([os.path.join(W, "twostage_v4.py"), os.path.join(W, "fixtures_v4", c + ".json")])
    first = (o or e).decode().splitlines()[0] if (o or e) else ""
    ok += first == want
record("X03", ok == 8, f"{ok}/8 v4 interval expectations (v4 record; in v5 these are interval_unsupported, see Y02)")

# ---------- X04
d = scratch("x04"); o4 = os.path.join(d, "o")
rc, o, e = run([os.path.join(W, "check_v4.py"), "--out", o4])
same = False
try:
    same = (rc == 0 and subprocess.run(["diff", "-r", os.path.join(o4, "fixtures_v4"), os.path.join(W, "fixtures_v4")], capture_output=True).returncode == 0
            and subprocess.run(["diff", "-r", os.path.join(o4, "pinned_v4"), os.path.join(W, "pinned_v4")], capture_output=True).returncode == 0
            and open(os.path.join(o4, "check_v4.out"), "rb").read() == open(os.path.join(W, "check_v4.out"), "rb").read())
except OSError: same = False
txt = open(os.path.join(W, "check_v4.out")).read()
record("X04", same and txt.rstrip("\n").splitlines()[-1] == "all v4 checks ok: True" and txt.count("ok=False") == 0, f"same={same}; last line ok; ok=False count {txt.count('ok=False')}")
shutil.rmtree(d)

# ---------- X05 (mutants, long)
if MUT:
    d = scratch("x05"); rc, o, e = run([os.path.join(W, "mutants_v4.py"), "--out", os.path.join(d, "o")])
    last = o.decode().strip().splitlines()[-1] if o.strip() else ""
    same = os.path.exists(os.path.join(d, "o", "mutants_v4.out")) and open(os.path.join(d, "o", "mutants_v4.out"), "rb").read() == open(os.path.join(W, "mutants_v4.out"), "rb").read()
    record("X05", rc == 0 and last == "mutants killed: 39/39", f"{last}; byte-identical to work/mutants_v4.out: {same}")
    shutil.rmtree(d)
else:
    print("X05: not run (needs --mutants; about 35 minutes)")

# ---------- X06
d = scratch("x06"); rc, o, e = run([os.path.join(W, "treehash_v4.py"), "--out", os.path.join(d, "o"), os.path.join(W, "tree_example_v4")])
ref_same = open(os.path.join(d, "o", "manifest.txt"), "rb").read() == open(os.path.join(W, "tree_example_v4_manifest.txt"), "rb").read()
d2 = os.path.join(d, "b"); rc2, o2, e2 = run([os.path.join(H, "treehash.py"), "--out", d2, os.path.join(W, "tree_example_v4")])
b_same = open(os.path.join(d2, "manifest.txt"), "rb").read() == open(os.path.join(W, "tree_example_v4_manifest.txt"), "rb").read()
th = hashlib.sha256(open(os.path.join(W, "tree_example_v4_manifest.txt"), "rb").read()).hexdigest()
cp = os.path.join(d, "copy"); shutil.copytree(os.path.join(W, "tree_example_v4"), cp); os.symlink("a.txt", os.path.join(cp, "link.txt"))
rc3, o3, e3 = run([os.path.join(H, "treehash.py"), "--out", os.path.join(d, "c"), cp])
record("X06", ref_same and b_same and th == "d620ac35e6de7b754c73fb9d008cddc1e59a0eb92624943fe697a1abeba61a26" and rc3 == 2 and e3.startswith(b"DENY symlink_present"),
       f"reference same={ref_same}; build treehash same={b_same}; tree hash {th[:8]}; symlink copy rc={rc3} {e3.decode().strip()}")
shutil.rmtree(d)

# ---------- receipt helpers for the build verifier
def split_case(src_dir, dst):
    """Copy a v5 reference case into scratch and split Ork's record out of case.json into a separate scratch record file."""
    shutil.copytree(src_dir, dst)
    case = json.load(open(os.path.join(dst, "case.json")))
    ex = case.pop("experiment", {})
    ork = {"experiment_preregs": ex.get("ork_experiment_preregs", []), "log": case.pop("ork_log", [])}
    case["readme_preregs"] = ex.get("readme_preregs", []); case["stamp_a_prereg_id"] = ex.get("stamp_a_prereg_id")
    json.dump(case, open(os.path.join(dst, "case_build.json"), "w"), indent=1)
    json.dump(ork, open(os.path.join(dst, "ork_record_scratch.json"), "w"), indent=1)
    return case, ork
def build_check(case_path, ork_path, d):
    _n[0] += 1
    rc, o, e = run([os.path.join(H, "receipt_check.py"), "--out", os.path.join(d, f"o{_n[0]}"), "--ork-record", ork_path, case_path])
    return rc, (e.decode().strip() if rc else "ACCEPT")

# ---------- X07 (v4 reference verifier on v4 cases)
exp7 = {"r01": (0, ""), "r08": (0, ""), "r02": (2, "receipt_invalid"), "r03": (2, "receipt_invalid"), "r04": (2, "stamp_a_resubmitted"),
        "r05": (2, "receipt_inventory_mismatch"), "r06": (2, "seed_collision"), "r07": (2, "stamp_b_mismatch")}
ok = 0; got7 = []
for c in sorted(os.listdir(os.path.join(W, "receipt_cases_v4"))):
    d = scratch("x07"); rc, o, e = run([os.path.join(W, "receipt_check_v4.py"), "--out", os.path.join(d, "o"), os.path.join(W, "receipt_cases_v4", c, "case.json")])
    want = exp7[c[:3]]; good = rc == want[0] and (want[1] == "" or want[1] in e.decode())
    ok += good; got7.append(f"{c[:3]} rc={rc}"); shutil.rmtree(d)
record("X07", ok == 8, f"{ok}/8 " + " ".join(got7))

# ---------- X08
d = scratch("x08"); rc, o, e = run([os.path.join(W, "oracle_v4.py"), "--out", os.path.join(d, "o")])
same = open(os.path.join(d, "o", "oracle_v4.out"), "rb").read() == open(os.path.join(W, "oracle_v3.out"), "rb").read()
record("X08", rc == 0 and same, f"oracle_v4.out == oracle_v3.out: {same}")
shutil.rmtree(d)

# ---------- X09 / Y05 (historical documents are not in the experiment folder)
print("X09: not reproducible from the experiment folder (v1-v3 PACK/DONE-WHEN are research documents, not shipped); left to the review against the research folder")
print("Y05: not reproducible from the experiment folder (v1-v4 PACK/DONE-WHEN are research documents, not shipped); left to the review against the research folder")

# ---------- Y01
ok = 0; tot = 0
for f in sorted(os.listdir(os.path.join(W, "fixtures_v5"))):
    if f.startswith(("iv", "f51")): continue
    tot += 1
    a = run([os.path.join(W, "twostage_v4.py"), os.path.join(W, "fixtures_v5", f)]); b = run([os.path.join(W, "twostage_v5.py"), os.path.join(W, "fixtures_v5", f)])
    c = run([os.path.join(H, "twostage.py"), os.path.join(W, "fixtures_v5", f)])
    ok += (a == b == c)
record("Y01", ok == tot == 85, f"{ok}/{tot} non-interval fixtures: v4, v5 and build agree on exit, stdout, stderr (expected 85)")

# ---------- Y02 and K1/K2 on the build gate
y2 = [("f51a_mixed_corner", 2, "DENY interval_unsupported"), ("f51b_nonmonotone", 2, "DENY interval_unsupported"), ("f51e_one_field_interval", 2, "DENY interval_unsupported")] + \
     [(c, 2, "DENY interval_unsupported") for c in exp3] + [("f51c_mixed_corner_point", 1, "ESCALATE refuse_uninformative"), ("f51d_nonmonotone_interior_point", 1, "ESCALATE refuse_uninformative")]
ok = 0
for c, wrc, want in y2:
    rc, o, e = run([os.path.join(H, "twostage.py"), os.path.join(W, "fixtures_v5", c + ".json")])
    first = (o or e).decode().splitlines()[0] if (o or e) else ""
    ok += rc == wrc and first.startswith(want) and (rc != 2 or (o == b"" and e.count(b"\n") == 1 and b"Traceback" not in e))
record("Y02", ok == 13, f"{ok}/13 build twostage.py")
ok = 0; tot = 0; bad = []
for f in sorted(os.listdir(os.path.join(W, "pinned_v5"))):
    b = stem(f); tot += 1
    rc, got = gate_out(os.path.join(H, "twostage.py"), os.path.join(W, "fixtures_v5", b + ".json"))
    if got == open(os.path.join(W, "pinned_v5", f), "rb").read(): ok += 1
    else: bad.append(f)
record("K1", ok == tot == 98, f"{ok}/{tot} build twostage.py outputs byte-identical to pinned_v5 {bad[:5]}")

# ---------- Y03
d = scratch("y03"); rc, o, e = run([os.path.join(W, "check_v5.py"), "--out", os.path.join(d, "o")])
try:
    same = (rc == 0 and subprocess.run(["diff", "-r", os.path.join(d, "o", "fixtures_v5"), os.path.join(W, "fixtures_v5")], capture_output=True).returncode == 0
            and subprocess.run(["diff", "-r", os.path.join(d, "o", "pinned_v5"), os.path.join(W, "pinned_v5")], capture_output=True).returncode == 0
            and open(os.path.join(d, "o", "check_v5.out"), "rb").read() == open(os.path.join(W, "check_v5.out"), "rb").read())
except OSError: same = False
txt = open(os.path.join(W, "check_v5.out")).read(); mtxt = open(os.path.join(W, "mutants_v5.out")).read()
v1 = [l.strip() for l in mtxt.splitlines() if l.strip().startswith("V1 ")]
shutil.rmtree(d)
if MUT:
    d = scratch("y03m"); rc, o, e = run([os.path.join(W, "mutants_v5.py"), "--out", os.path.join(d, "o")])
    msame = os.path.exists(os.path.join(d, "o", "mutants_v5.out")) and open(os.path.join(d, "o", "mutants_v5.out"), "rb").read() == mtxt.encode()
    last = o.decode().strip().splitlines()[-1] if o.strip() else ""
    shutil.rmtree(d)
    record("Y03", same and txt.rstrip("\n").splitlines()[-1] == "all v5 checks ok: True" and msame and last == "mutants killed: 37/37" and any("KILLED" in l for l in v1),
           f"check same={same}; mutants same={msame}; {last}; V1: {v1}")
else:
    record("Y03", same and txt.rstrip("\n").splitlines()[-1] == "all v5 checks ok: True", f"check same={same}; mutant part not run (needs --mutants; about 25 minutes); recorded V1: {v1}; recorded last line: {mtxt.strip().splitlines()[-1]}")

# ---------- Y04, X10, X11, X20: v5 reference verifier and build verifier on r01-r10
expY = {"r01": (0, ""), "r08": (0, ""), "r02": (2, "receipt_invalid"), "r03": (2, "receipt_invalid"), "r04": (2, "stamp_a_resubmitted"),
        "r05": (2, "receipt_inventory_mismatch"), "r06": (2, "seed_collision"), "r07": (2, "stamp_b_mismatch"), "r09": (2, "stamp_b_mismatch"), "r10": (2, "prereg_mismatch")}
okr = 0; okb = 0; got = []
for c in sorted(os.listdir(os.path.join(W, "receipt_cases_v5"))):
    src = os.path.join(W, "receipt_cases_v5", c)
    d = scratch("y04"); rc, o, e = run([os.path.join(W, "receipt_check_v5.py"), "--out", os.path.join(d, "o"), os.path.join(src, "case.json")])
    want = expY[c[:3]]; okr += rc == want[0] and (want[1] == "" or want[1] in e.decode())
    cd = os.path.join(d, "case"); split_case(src, cd)
    brc, bmsg = build_check(os.path.join(cd, "case_build.json"), os.path.join(cd, "ork_record_scratch.json"), d)
    good = brc == want[0] and (want[1] == "" or want[1] in bmsg)
    okb += good; got.append(f"{c[:3]} ref_rc={rc} build_rc={brc}{'' if good else ' [' + bmsg + ']'}")
    shutil.rmtree(d)
record("Y04", okr == 10, f"reference receipt_check_v5.py {okr}/10")
record("X20", okb == 10, f"build receipt_check.py on v5 cases r01-r10 {okb}/10: " + "; ".join(got))

def derive(sa, tok):
    return int.from_bytes(hashlib.sha256(sa.encode("ascii") + tok).digest()[:8], "big") % 10 ** 9
def token_of(p):
    return open(p, "rb").read().split(b"\ntoken:")[1].split(b"\n")[0]

# X10: seed from the smallest NNN, list order reversed
d = scratch("x10"); cd = os.path.join(d, "case"); case, ork = split_case(os.path.join(W, "receipt_cases_v5", "r09_reissue_listed_first"), cd)
sa = case["stamp_a_sha256"]; s1 = derive(sa, token_of(os.path.join(cd, "ORK-RECEIPT-001.txt"))); s2 = derive(sa, token_of(os.path.join(cd, "ORK-RECEIPT-002.txt")))
case["receipts"] = ["ORK-RECEIPT-002.txt", "ORK-RECEIPT-001.txt"]; case["stamp_b"]["seed"] = s1
json.dump(case, open(os.path.join(cd, "a.json"), "w")); ra = build_check(os.path.join(cd, "a.json"), os.path.join(cd, "ork_record_scratch.json"), d)
case["stamp_b"]["seed"] = s2; json.dump(case, open(os.path.join(cd, "b.json"), "w")); rb = build_check(os.path.join(cd, "b.json"), os.path.join(cd, "ork_record_scratch.json"), d)
ork["log"].reverse(); json.dump(ork, open(os.path.join(cd, "ork_rev.json"), "w")); case["stamp_b"]["seed"] = s1
json.dump(case, open(os.path.join(cd, "c.json"), "w")); rc_ = build_check(os.path.join(cd, "c.json"), os.path.join(cd, "ork_rev.json"), d)
record("X10", ra[0] == 0 and rb[0] == 2 and "stamp_b_mismatch" in rb[1] and rc_[0] == 0,
       f"r09 listed 002 first: Stamp B seed from 001 ({s1}) -> {ra[1]}; seed from 002 ({s2}) -> {rb[1]}; Ork log reversed -> {rc_[1]}")
shutil.rmtree(d)

# X11: r10 abandoned prereg missing; honest abandoned listing accepted
d = scratch("x11"); cd = os.path.join(d, "case"); case, ork = split_case(os.path.join(W, "receipt_cases_v5", "r10_abandoned_prereg_missing"), cd)
r0 = build_check(os.path.join(cd, "case_build.json"), os.path.join(cd, "ork_record_scratch.json"), d)
case["readme_preregs"] = [{"prereg_id": "P1", "status": "abandoned", "reason": "no Stamp B sent"}] + [x for x in case["readme_preregs"] if x["prereg_id"] != "P1"]
json.dump(case, open(os.path.join(cd, "honest.json"), "w")); r1 = build_check(os.path.join(cd, "honest.json"), os.path.join(cd, "ork_record_scratch.json"), d)
case["readme_preregs"][0]["reason"] = " "; json.dump(case, open(os.path.join(cd, "noreason.json"), "w")); r2 = build_check(os.path.join(cd, "noreason.json"), os.path.join(cd, "ork_record_scratch.json"), d)
record("X11", r0[0] == 2 and "prereg_mismatch" in r0[1] and r2[0] == 2 and "prereg_mismatch" in r2[1],
       f"r10 -> {r0[1]}; P1 listed abandoned with reason -> {r1[1]}; abandoned with blank reason -> {r2[1]}")
shutil.rmtree(d)

# ---------- X12: root ORK-RECEIPT-NNN excluded; subfolder and 4-digit included
d = scratch("x12"); t = os.path.join(d, "t"); os.makedirs(os.path.join(t, "sub"))
for p, s in (("a.txt", "a"), ("ORK-RECEIPT-001.txt", "r1"), ("ORK-RECEIPT-0001.txt", "r4"), ("sub/ORK-RECEIPT-002.txt", "r2"), ("STAMP-B.txt", "b")):
    open(os.path.join(t, p), "w").write(s)
rc, o, e = run([os.path.join(H, "treehash.py"), "--out", os.path.join(d, "o"), t])
lines = [l.split("  ", 1)[1] for l in open(os.path.join(d, "o", "manifest.txt")).read().splitlines()]
record("X12", rc == 0 and lines == ["ORK-RECEIPT-0001.txt", "a.txt", "sub/ORK-RECEIPT-002.txt"], f"listed: {lines}")
shutil.rmtree(d)

# ---------- X13: control character or non-UTF-8 name -> DENY bad_name
d = scratch("x13"); res = []
for nm in (b"x\ny.txt", b"\xff.txt", b"tab\t.txt"):
    t = os.path.join(d, "t%d" % len(res)); os.makedirs(t); open(os.path.join(t, "a.txt"), "w").write("a")
    fd = os.open(os.path.join(os.fsencode(t), nm), os.O_WRONLY | os.O_CREAT, 0o644); os.write(fd, b"x"); os.close(fd)
    _n[0] += 1; rc, o, e = run([os.path.join(H, "treehash.py"), "--out", os.path.join(d, f"o{_n[0]}"), t])
    res.append((nm, rc, e.decode("utf-8", "replace").strip(), o == b""))
record("X13", all(rc == 2 and m.startswith("DENY bad_name") and noout for _, rc, m, noout in res), "; ".join(f"{nm!r} rc={rc} {m}" for nm, rc, m, _ in res))
shutil.rmtree(d)
print("X14: not applicable (only under FIX-R4-1(b); Ork chose (a))")

# ---------- X15: repeated token; receipt name with path or '..'
d = scratch("x15"); cd = os.path.join(d, "case"); case, ork = split_case(os.path.join(W, "receipt_cases_v5", "r08_two_receipts_same_stamp_a"), cd)
t1 = token_of(os.path.join(cd, "ORK-RECEIPT-001.txt")); p2 = os.path.join(cd, "ORK-RECEIPT-002.txt")
b = open(p2, "rb").read(); t2 = token_of(p2); open(p2, "wb").write(b.replace(b"token:" + t2, b"token:" + t1))
r0 = build_check(os.path.join(cd, "case_build.json"), os.path.join(cd, "ork_record_scratch.json"), d)
res = [("same token twice", r0)]
for bad in ("../ORK-RECEIPT-001.txt", "sub/ORK-RECEIPT-001.txt"):
    c2 = dict(case); c2["receipts"] = [bad] + list(case["receipts"])[1:]
    o2 = json.loads(json.dumps(ork))
    for L in o2["log"]:
        if L["prereg_id"] == case["prereg_id"] and L["receipt"] == case["receipts"][0]: L["receipt"] = bad
    json.dump(c2, open(os.path.join(cd, "bad.json"), "w")); json.dump(o2, open(os.path.join(cd, "bado.json"), "w"))
    res.append((bad, build_check(os.path.join(cd, "bad.json"), os.path.join(cd, "bado.json"), d)))
record("X15", all(r[0] == 2 for _, r in res) and "token_reused" in r0[1] and all("receipt_invalid" in r[1] for _, r in res[1:]), "; ".join(f"{n} -> rc={r[0]} {r[1]}" for n, r in res))
shutil.rmtree(d)

# ---------- X16: independent oracle (Pascal rows, no math.comb, no import of the gate) recomputes build outputs
_PASCAL = {0: [1]}
def pascal_row(n):
    if n not in _PASCAL:
        row = [1]
        for i in range(1, n + 1):
            row = [1] + [row[k] + row[k + 1] for k in range(len(row) - 1)] + [1]
            _PASCAL[i] = row
    return _PASCAL[n]
from fractions import Fraction as F
def bw(n, lo, hi, p):
    a, b = p.numerator, p.denominator; row = pascal_row(n)
    return F(sum(row[j] * a ** j * (b - a) ** (n - j) for j in range(lo, hi + 1)), b ** n)
_TSP_CACHE = {}
def tsp(h, m, R, tol, p, q):
    key = (h["units"], h["lo"], h["hi"], m, R, tol, p, q)
    if key in _TSP_CACHE: return _TSP_CACHE[key]
    gm = bw(h["units"], h["lo"], h["hi"], q)
    pn, pd = gm.numerator, gm.denominator; rowR = pascal_row(R)
    cum = [0]
    for x in range(R + 1): cum.append(cum[-1] + rowR[x] * pn ** x * (pd - pn) ** (R - x))
    a, b = p.numerator, p.denominator; rowm = pascal_row(m); num = 0
    for c in range(m + 1):
        gc = bw(h["units"], h["lo"], h["hi"], F(c, m))
        lo = max(-(-(R * (gc - tol)).numerator // (R * (gc - tol)).denominator), 0)
        hi = min((R * (gc + tol)).numerator // (R * (gc + tol)).denominator, R)
        win = (cum[hi + 1] - cum[lo]) if lo <= hi else 0
        num += rowm[c] * a ** c * (b - a) ** (m - c) * win
    res = F(num, (b ** m) * (pd ** R))
    _TSP_CACHE[key] = res
    return res
def dec(x):
    s = x * 10 ** 6; w = s.numerator // s.denominator
    if (s - w) * 2 >= 1: w += 1
    t = str(w).rjust(7, "0"); return t[:-6] + "." + t[-6:]
def shown(x):
    if x is None: return "n/a"
    return f"{x.numerator}/{x.denominator}~{dec(x)}" if x.denominator.bit_length() < 80 else f"~{dec(x)}"
def is_interval(h):
    return any(isinstance(h.get(k), dict) and any(str(v).startswith("[") for v in h[k].values()) for k in ("working", "half", "chance"))
ag = tt = 0; fx_ok = 0; fx_n = 0
for f in sorted(os.listdir(os.path.join(W, "fixtures_v5"))):
    try: dd = json.load(open(os.path.join(W, "fixtures_v5", f), encoding="utf-8-sig"))
    except Exception: continue
    if not isinstance(dd, dict) or dd.get("schema") != "w60-twostage/1": continue
    rc, o, e = run([os.path.join(H, "twostage.py"), os.path.join(W, "fixtures_v5", f)])
    if rc == 2: continue
    lines = o.decode().splitlines(); m, R, tol = dd["params"]["pilot_size"], dd["params"]["reps"], F(dd["params"]["tol"])
    rule = {k: F(1) for k in ("working", "half", "chance")}; fx_n += 1; good = True
    for h in dd["hypotheses"]:
        vals = {}
        for k in ("working", "half", "chance"):
            vals[k] = None if h[k] is None else tsp(h, m, R, tol, F(h[k]["pilot"]), F(h[k]["main"]))
            rule[k] = None if (vals[k] is None or rule[k] is None) else rule[k] * vals[k]
        line = next(l for l in lines if l.startswith(f"hyp {h['id']} "))
        for k in vals:
            tt += 1; hit = f" {k}={shown(vals[k])} " in line + " "; ag += hit; good = good and hit
    line = next(l for l in lines if l.startswith("rule ALL "))
    for k in rule:
        tt += 1; hit = f" {k}={shown(rule[k])} " in line + " "; ag += hit; good = good and hit
    fx_ok += good
ag1 = tt1 = 0
for f in sorted(os.listdir(os.path.join(W, "fixtures"))):
    rc, o, e = run([os.path.join(H, "gate.py"), os.path.join(W, "fixtures", f)])
    if rc == 2: continue
    dd = json.load(open(os.path.join(W, "fixtures", f), encoding="utf-8"))
    lines = o.decode().splitlines(); rule = {k: F(1) for k in ("working", "half", "chance")}
    for h in dd["hypotheses"]:
        vals = {k: (None if h[k] is None else bw(h["units"], h["lo"], h["hi"], F(h[k]))) for k in ("working", "half", "chance")}
        for k in vals: rule[k] = None if (vals[k] is None or rule[k] is None) else rule[k] * vals[k]
        line = next(l for l in lines if l.startswith(f"hyp {h['id']} "))
        for k in vals:
            tt1 += 1; ag1 += f" {k}={shown(vals[k])} " in line + " "
    line = next(l for l in lines if l.startswith("rule ALL "))
    for k in rule:
        tt1 += 1; ag1 += f" {k}={shown(rule[k])} " in line + " "
record("X16", ag == tt and tt > 0 and ag1 == tt1 and tt1 > 0, f"two-stage build outputs: {ag}/{tt} values agree ({fx_ok}/{fx_n} accepted fixtures); one-stage build outputs: {ag1}/{tt1}")

# ---------- X17: closed DENY set includes interval_unsupported at the bad_rational position
import re
src = open(os.path.join(H, "twostage.py")).read(); src1 = open(os.path.join(H, "gate.py")).read()
codes2 = sorted(set(re.findall(r'Deny\("([a-z0-9_]+)"', src))); codes1 = sorted(set(re.findall(r'Deny\("([a-z0-9_]+)"', src1)))
# priority: an interval rate together with a later-priority fault (duplicate id) must still give interval_unsupported
d = scratch("x17"); base = json.load(open(os.path.join(W, "fixtures_v5", "f51e_one_field_interval.json")))
if len(base["hypotheses"]) >= 1:
    import copy
    dup = copy.deepcopy(base); h2 = copy.deepcopy(dup["hypotheses"][0]); dup["hypotheses"].append(h2)
    json.dump(dup, open(os.path.join(d, "dup.json"), "w"))
    rc, o, e = run([os.path.join(H, "twostage.py"), os.path.join(d, "dup.json")])
else: rc, e = -1, b""
record("X17", "interval_unsupported" in codes2 and "interval_unsupported" in codes1 and "bounds_too_loose" in codes1 and rc == 2 and e.startswith(b"DENY interval_unsupported"),
       f"two-stage codes {codes2}; one-stage codes {codes1}; interval + duplicate id -> rc={rc} {e.decode().strip()}")
shutil.rmtree(d)

# ---------- X18: receipt names
d = scratch("x18"); cd = os.path.join(d, "case"); case, ork = split_case(os.path.join(W, "receipt_cases_v5", "r01_valid"), cd)
res = []
for nm in ("ORK-RECEIPT.txt", "ORK-RECEIPT-000.txt", "ORK-RECEIPT-1.txt", "ORK-RECEIPT-01.txt", "ORK-RECEIPT-0001.txt", "ORK-RECEIPT-00a.txt"):
    c2 = json.loads(json.dumps(case)); c2["receipts"] = [nm]; o2 = json.loads(json.dumps(ork))
    for L in o2["log"]:
        if L["prereg_id"] == case["prereg_id"]: L["receipt"] = nm
    json.dump(c2, open(os.path.join(cd, "n.json"), "w")); json.dump(o2, open(os.path.join(cd, "no.json"), "w"))
    res.append((nm, build_check(os.path.join(cd, "n.json"), os.path.join(cd, "no.json"), d)))
# symlink receipt
os.remove(os.path.join(cd, "ORK-RECEIPT-001.txt")); os.symlink("missing-target.txt", os.path.join(cd, "ORK-RECEIPT-001.txt"))
rs = build_check(os.path.join(cd, "case_build.json"), os.path.join(cd, "ork_record_scratch.json"), d)
record("X18", all(r[0] == 2 and "receipt_invalid" in r[1] for _, r in res) and rs[0] == 2 and "receipt_invalid" in rs[1],
       "; ".join(f"{n} -> rc={r[0]} {r[1]}" for n, r in res) + f"; symlink receipt -> rc={rs[0]} {rs[1]}; single receipt named ORK-RECEIPT-001.txt -> see Y04 r01")
shutil.rmtree(d)

# ---------- X19: Ork record read from --ork-record; copy inside case refused; README prereg list vs Ork record
d = scratch("x19"); cd = os.path.join(d, "case"); shutil.copytree(os.path.join(W, "receipt_cases_v5", "r01_valid"), cd)
rc_copy, o, e = run([os.path.join(H, "receipt_check.py"), "--out", os.path.join(d, "o1"), "--ork-record", os.path.join(cd, "case.json"), os.path.join(cd, "case.json")])
readme = open(os.path.join(H, "README.md"), encoding="utf-8").read()
listed = re.findall(r"^- (\S+) (active|abandoned.*)$", readme.split("## Prereg ids of this experiment")[1].split("##")[0], re.M)
msg = ""
if ORK:
    try:
        ork = json.load(open(ORK, encoding="utf-8")); ids = list(ork["experiment_preregs"]); osha = sha(ORK)
        same = sorted(x[0] for x in listed) == sorted(ids)
        msg = f"Ork record hash {osha}; Ork experiment preregs {ids}; README prereg list {listed}; equal: {same}; Ork log entries: {len(ork['log'])}"
    except (OSError, ValueError, KeyError) as ex:
        same = False; msg = f"Ork record unreadable: {ex}"
else:
    same = False; msg = "no --ork-record given"
record("X19", rc_copy == 2 and b"ork_record_in_case" in e and same and listed == [("W60-P1", "active")] and "No receipt yet." in readme,
       f"case.json carrying Ork's record copy -> rc={rc_copy} {e.decode().strip()}; {msg}")
shutil.rmtree(d)

# ---------- K3: one-stage build gate vs pinned v1 (reported as is)
k3 = []
for f in sorted(os.listdir(os.path.join(W, "pinned"))):
    b = stem(f); dd = json.load(open(os.path.join(W, "fixtures", b + ".json")))
    rc, got = gate_out(os.path.join(H, "gate.py"), os.path.join(W, "fixtures", b + ".json"))
    same = got == open(os.path.join(W, "pinned", f), "rb").read()
    first = got.decode().splitlines()[0]
    k3.append(f"{b} seed={dd['params']['seed']} {'same' if same else 'differs'} rc={rc} {first}")
print("K3 (one-stage build gate vs pinned v1, reported as is): " + "; ".join(k3))
# bounds_too_loose
d = scratch("k3"); dd = json.load(open(os.path.join(W, "fixtures", "s02_replay_208_h1.json"))); dd["params"]["certain_ceiling"] = "1"
json.dump(dd, open(os.path.join(d, "loose.json"), "w")); rc, o, e = run([os.path.join(H, "gate.py"), os.path.join(d, "loose.json")])
print(f"K3 bounds: certain_ceiling=1 -> rc={rc} {e.decode().strip()}")
shutil.rmtree(d)

# ---------- placeholder seed 0 input
rc, o, e = run([os.path.join(H, "twostage.py"), os.path.join(H, "prereg_gate_input.json")])
print(f"placeholder prereg_gate_input.json -> rc={rc} " + " | ".join(o.decode().splitlines()))

# ---------- hygiene
bad = [os.path.join(dp, x) for dp, dn, fn in os.walk(H) for x in dn + fn if x == "__pycache__" or x.endswith(".pyc")]
record("hygiene", not bad, f"__pycache__/pyc under experiment folder: {len(bad)}")
# clean up scratch --out
shutil.rmtree(OUTD)
print(f"scratch --out removed: {not os.path.exists(OUTD)}")
nok = sum(1 for _, ok, _ in RESULTS if ok)
print(f"rows ok: {nok}/{len(RESULTS)}")
sys.exit(0 if nok == len(RESULTS) else 1)
