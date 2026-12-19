"""W60 v2 checks for twostage.py (stdlib). Writes fixtures_v2/, pinned_v2/ and check_v2.out under --out DIR.
--out must be a new or empty folder (realpath) and must not be work/ or anything inside it.
Covers: pinned scenarios incl. the W60 H1 regression fixture, cap table, DENY map with duals, closed DENY set,
two-stage bit budget, and prototype-level evasion tests for module shadowing and --out handling."""
import copy, json, os, re, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: check_v2.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep) or OUTD == os.path.dirname(H): usage("--out must not be work/, inside it, or above it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new or empty folder")
PY = [sys.executable, "-I", "-B"]
def base(**pp):
    P = {"pilot_size": 40, "reps": 40, "tol": "1/10", "seed": 424243, "used_seeds": [], "as_of_step": 0, "expiry_step": 1,
         "on_unmeasured": "HOLD", "on_expiry": "ESCALATE"}
    P.update(pp); return P
def arm(i, w, h, c, units=5, lo=4, hi=5):
    return {"id": i, "units": units, "lo": lo, "hi": hi, "working": {"pilot": w, "main": w},
            "half": None if h is None else {"pilot": w, "main": h}, "chance": {"pilot": c, "main": w}}
def doc(hs, **pp): return {"schema": "w60-twostage/1", "params": base(**pp), "hypotheses": hs}
REG = json.load(open(os.path.join(H, "v2fx", "regress_w60_h1.json")))
SCEN = {
    "v2s01_regress_w60_h1": REG,
    "v2s02_healthy_small": doc([arm("T", "9/10", "4/5", "1/4")]),
    "v2s03_hold_unmeasured": doc([arm("T", "9/10", None, "1/4")]),
    "v2s04_expired": doc([arm("T", "9/10", "4/5", "1/4")], as_of_step=2),
    "v2s05_seed_lab_w59": doc([arm("T", "9/10", "4/5", "1/4")], seed=150),
    "v2s06_seed_lab_w60": doc([arm("T", "9/10", "4/5", "1/4")], seed=762603805),
    "v2s07_seed_lab_208": doc([arm("T", "9/10", "4/5", "1/4")], seed=51720361),
    "v2s08_near_certain": doc([arm("T", "19/20", "9/10", "1/10")]),
    "v2s09_power_boundary": {"schema": "w60-twostage/1",
        "params": {"pilot_size": 1, "reps": 1, "tol": "0", "seed": 424243, "used_seeds": [], "as_of_step": 0, "expiry_step": 1,
                   "on_unmeasured": "HOLD", "on_expiry": "ESCALATE"},
        "hypotheses": [{"id": "B", "units": 1, "lo": 0, "hi": 0, "working": {"pilot": "1/2", "main": "1/2"},
                        "half": {"pilot": "1/2", "main": "1/2"}, "chance": {"pilot": "1/2", "main": "1/2"}}]},
}
Q = "999999999999999999999999"; W = "999999999999999999999989"
CORNER = doc([{"id": f"C{i+1}", "units": 16, "lo": 1, "hi": 15, "working": {"pilot": f"{W}/{Q}", "main": f"{W}/{Q}"},
               "half": {"pilot": f"{W}/{Q}", "main": f"999999999999999999999983/{Q}"}, "chance": {"pilot": f"1/{Q}", "main": f"{W}/{Q}"}}
              for i in range(4)], pilot_size=255, reps=256)
def dump(d): return json.dumps(d, indent=1).encode()
def pad(n):
    b = dump(SCEN["v2s02_healthy_small"]); return b + b" " * (n - len(b))
def arms(n, w="9/10"): return [arm(f"T{i}", w, "4/5", "1/4") for i in range(1, n + 1)]
def deep5(d):  # depth 5: root > params > used_seeds > list > list
    d = copy.deepcopy(d); d["params"]["used_seeds"] = [[[1]]]; return d
CAPS = [  # name, cap-1, cap, cap+1, cap+1 code
    ("bytes", pad(65535), pad(65536), pad(65537), "input_too_large"),
    ("depth", dump({"schema": "w60-twostage/1", "params": {}, "hypotheses": []}), dump(SCEN["v2s02_healthy_small"]), dump(deep5(SCEN["v2s02_healthy_small"])), "too_deep"),
    ("hypotheses", dump(doc(arms(3), pilot_size=10)), dump(doc(arms(4), pilot_size=10)), dump(doc(arms(5), pilot_size=10)), "count_cap"),
    ("units", dump(doc([arm("T", "9/10", "4/5", "1/4", units=15, lo=4, hi=15)])), dump(doc([arm("T", "9/10", "4/5", "1/4", units=16, lo=4, hi=16)])),
     dump(doc([arm("T", "9/10", "4/5", "1/4", units=17, lo=4, hi=17)])), "count_cap"),
    ("pilot", dump(doc(arms(1), pilot_size=511)), dump(doc(arms(1), pilot_size=512)), dump(doc(arms(1), pilot_size=513)), "count_cap"),
    ("reps", dump(doc(arms(1), reps=255)), dump(doc(arms(1), reps=256)), dump(doc(arms(1), reps=257)), "count_cap"),
    ("grid", dump(doc(arms(2), pilot_size=511)), dump(doc(arms(3), pilot_size=341)), dump(doc(arms(2), pilot_size=512)), "grid_too_large"),
    ("used_seeds", dump(doc(arms(1), used_seeds=list(range(1000, 1031)))), dump(doc(arms(1), used_seeds=list(range(1000, 1032)))),
     dump(doc(arms(1), used_seeds=list(range(1000, 1033)))), "count_cap"),
    ("id_length", dump(doc([arm("T" * 15, "9/10", "4/5", "1/4")])), dump(doc([arm("T" * 16, "9/10", "4/5", "1/4")])), dump(doc([arm("T" * 17, "9/10", "4/5", "1/4")])), "bad_id"),
    ("int_digits", dump(doc(arms(1), seed=12345678)), dump(doc(arms(1), seed=123456789)), dump(doc(arms(1), seed=1234567890)), "bad_number"),
    ("rational_digits", dump(doc(arms(1), tol="1/" + "9" * 23)), dump(doc(arms(1), tol="1/" + "9" * 24)), dump(doc(arms(1), tol="1/" + "9" * 25)), "bad_rational"),
]
B = dump(SCEN["v2s02_healthy_small"]).decode()
def mut(f):
    d = json.loads(B); f(d); return dump(d)
DENYS = [
    ("bom_rejected", "deny_bom", b"\xef\xbb\xbf" + B.encode()),
    ("bad_utf8", "deny_utf8", B.encode().replace(b'"T"', b'"\xff"')),
    ("duplicate_key", "deny_dupkey", B.replace('"reps": 40,', '"reps": 40, "reps": 40,').encode()),
    ("bad_type", "deny_bool", B.replace('"reps": 40', '"reps": true').encode()),
    ("bad_type", "deny_float", B.replace('"reps": 40', '"reps": 40.0').encode()),
    ("non_finite", "deny_nan", B.replace('"reps": 40', '"reps": NaN').encode()),
    ("non_finite", "deny_inf", B.replace('"reps": 40', '"reps": Infinity').encode()),
    ("bad_number", "deny_negative", B.replace('"reps": 40', '"reps": -40').encode()),
    ("bad_json", "deny_json", B[:-3].encode()),
    ("bad_schema", "deny_schema", B.replace("w60-twostage/1", "w60-twostage/2").encode()),
    ("missing_field", "deny_missing", mut(lambda d: d.pop("hypotheses"))),
    ("bad_rational", "deny_rational_float_text", mut(lambda d: d["params"].__setitem__("tol", "0.1"))),
    ("empty_input", "deny_empty", dump(doc([]))),
    ("duplicate_id", "deny_dup_id", dump(doc([arm("T", "9/10", "4/5", "1/4")] * 2))),
    ("bad_on_unmeasured", "deny_on_unmeasured", dump(doc(arms(1), on_unmeasured="HEALTHY"))),
    ("bad_on_expiry", "deny_on_expiry", dump(doc(arms(1), on_expiry="HEALTHY"))),
    ("domain_error", "deny_lo_gt_hi", mut(lambda d: d["hypotheses"][0].__setitem__("lo", 6))),
    ("domain_error", "deny_rate_gt_1", mut(lambda d: d["hypotheses"][0]["working"].__setitem__("pilot", "7/6"))),
    ("unknown_key", "dual_unknown_key_and_missing", dump({"schema": "w60-twostage/1", "params": base(), "extra": 1})),
    ("grid_too_large", "dual_grid_and_dup_id", dump(doc([arm("T", "9/10", "4/5", "1/4")] * 2, pilot_size=512))),
    ("count_cap", "dual_count_cap_and_grid", dump(doc(arms(5), pilot_size=512))),
    ("bad_id", "dual_bad_id_and_rational", mut(lambda d: (d["hypotheses"][0].__setitem__("id", "1bad"), d["params"].__setitem__("tol", "0.1")))),
    ("bad_on_unmeasured", "dual_on_unmeasured_and_domain", dump(doc([arm("T", "9/10", "4/5", "1/4", lo=5, hi=4)], on_unmeasured="ESCALATE"))),
]
TABLE = ["bad_argv", "io_error", "not_regular_file", "input_too_large", "bom_rejected", "bad_utf8", "too_deep", "non_finite", "bad_number",
         "duplicate_key", "bad_json", "bad_type", "bad_schema", "unknown_key", "missing_field", "bad_id", "bad_rational", "empty_input",
         "count_cap", "grid_too_large", "duplicate_id", "bad_on_unmeasured", "bad_on_expiry", "domain_error", "bit_budget_exceeded"]
TOOL = os.path.join(H, "twostage.py")
def run(path, tool=TOOL, extra_env=None):
    env = dict(os.environ); env.update(extra_env or {})
    r = subprocess.run(PY + [tool] + ([path] if path else []), capture_output=True, text=True, env=env)
    return r.returncode, r.stdout, r.stderr
def code_of(r): return r[2].split(":")[0].split(" ")[1] if r[0] == 2 and r[2].startswith("DENY ") else None
def deny_ok(r): return r[0] == 2 and r[1] == "" and r[2].count("\n") == 1
def main():
    os.makedirs(OUTD, exist_ok=True)
    fx = os.path.join(OUTD, "fixtures_v2"); pn = os.path.join(OUTD, "pinned_v2")
    for d in (fx, pn): os.makedirs(d, exist_ok=True)
    out = ["== W60 v2 two-stage checks (python3 -I -B, stdlib)", "== scenarios (pinned_v2)"]
    for name, d in SCEN.items():
        p = os.path.join(fx, name + ".json"); open(p, "wb").write(dump(d)); r = run(p)
        open(os.path.join(pn, name + ".out"), "w").write(r[1])
        last = [l for l in r[1].splitlines() if l.startswith("rule ")]
        out.append(f"   {name:26s} exit {r[0]} | {r[1].splitlines()[0] if r[1] else r[2].strip()} | {last[0] if last else ''}")
    reg = open(os.path.join(pn, "v2s01_regress_w60_h1.out")).read()
    ok_reg = "rule ALL working=~0.466167" in reg and "status=underpowered" in reg.splitlines()[-1] and reg.startswith("ESCALATE refuse_uninformative")
    out.append(f"   regression: W60 H1 design refused as underpowered (rule working ~0.466167 < 1/2): {ok_reg}")
    open(os.path.join(fx, "bits_corner_v2.json"), "wb").write(dump(CORNER))
    out.append("== caps")
    allok = True
    for name, a, b, c, code in CAPS:
        rs = []
        for tag, data in (("m1", a), ("at", b), ("p1", c)):
            p = os.path.join(fx, f"cap_{name}_{tag}.json"); open(p, "wb").write(data); rs.append(run(p))
        ok = code_of(rs[0]) != code and (rs[0][0] in (0, 1) or name == "depth") and rs[1][0] in (0, 1) and code_of(rs[2]) == code and deny_ok(rs[2])
        allok &= ok
        note = " (cap-1 is a depth-2 doc: no valid doc has depth 2 or 3, so it is DENY missing_field, not too_deep)" if name == "depth" else ""
        out.append(f"   {name:16s} cap-1 exit {rs[0][0]}{' DENY ' + code_of(rs[0]) if code_of(rs[0]) else ''} | cap exit {rs[1][0]} | cap+1 exit {rs[2][0]} DENY {code_of(rs[2])} | ok={ok}{note}")
    out.append(f"cap table all as expected: {allok}")
    out.append("== DENY map (exit 2, empty stdout, exactly one stderr line)")
    dok = True
    for code, name, data in DENYS:
        p = os.path.join(fx, name + ".json"); open(p, "wb").write(data); r = run(p)
        ok = code_of(r) == code and deny_ok(r); dok &= ok
        out.append(f"   {code:20s} -> {str(code_of(r)):20s} | {name}.json | ok={ok}")
    rt = os.path.join(OUTD, "rt_v2"); os.makedirs(rt)
    good = os.path.join(fx, "v2s02_healthy_small.json")
    os.symlink(good, os.path.join(rt, "link.json")); os.mkfifo(os.path.join(rt, "fifo"))
    for code, label, argv in (("bad_argv", "no argument", []), ("not_regular_file", "symlink", [os.path.join(rt, "link.json")]),
                              ("not_regular_file", "fifo (no hang)", [os.path.join(rt, "fifo")]), ("not_regular_file", "directory", [rt]),
                              ("io_error", "missing file", [os.path.join(rt, "missing.json")])):
        r = subprocess.run(PY + [TOOL] + argv, capture_output=True, text=True); r = (r.returncode, r.stdout, r.stderr)
        ok = code_of(r) == code and deny_ok(r); dok &= ok
        out.append(f"   {code:20s} -> {str(code_of(r)):20s} | {label} | ok={ok}")
    out.append(f"DENY map all as expected: {dok}")
    src = open(TOOL).read(); raised = sorted(set(re.findall(r'Deny\("([a-z0-9_]+)"', src)))
    out.append(f"== closed DENY set: codes raised in twostage.py = priority table: {raised == sorted(TABLE)} ({len(TABLE)} codes)")
    import importlib.util
    spec = importlib.util.spec_from_file_location("twostage_v2_check", TOOL); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
    T.STATS["max_bits"] = 0; T.STATS["max_reduced_den_bits"] = 0
    for f in sorted(os.listdir(fx)):
        try: T.run(T.validate(T.load([os.path.join(fx, f)])))
        except T.Deny: continue
    D = 10 ** 24 - 1
    bound = (D ** max(n * min(512, 1023 // n) + n * 16 * 256 for n in range(1, 5))).bit_length()
    out.append("== bits (two-stage): unreduced denominator <= D^(n*m + n*units*R), D = 10^24-1, n*m <= grid cap 1023, m <= 512, n <= 4")
    out.append(f"   analytic bound: {bound}; BIT_BUDGET = {T.BIT_BUDGET}; equal: {bound == T.BIT_BUDGET}")
    out.append(f"   measured worst case (unreduced bits) over all fixtures_v2 incl. bits_corner_v2 = {T.STATS['max_bits']}; measured <= bound: {T.STATS['max_bits'] <= T.BIT_BUDGET}; corner reaches bound: {T.STATS['max_bits'] == T.BIT_BUDGET}")
    out.append(f"   (reduced denominators are smaller: max reduced denominator bits = {T.STATS['max_reduced_den_bits']})")
    out.append("== evasion tests (prototype level, FIX-5)")
    sh = os.path.join(rt, "shadow"); os.makedirs(sh); shutil.copy(TOOL, sh)
    res = []
    for mod in ("fractions", "json", "re"):
        open(os.path.join(sh, mod + ".py"), "w").write("raise SystemExit('shadow module loaded')\n")
    r = run(os.path.join(fx, "v2s01_regress_w60_h1.json"), tool=os.path.join(sh, "twostage.py"))
    res.append(("fractions/json/re shadow beside the script, regression fixture", r[0] == 1 and r[1].startswith("ESCALATE refuse_uninformative")))
    inj = os.path.join(rt, "inject"); os.makedirs(inj); open(os.path.join(inj, "fractions.py"), "w").write("raise SystemExit('injected')\n")
    r = run(os.path.join(fx, "v2s01_regress_w60_h1.json"), extra_env={"PYTHONPATH": inj})
    res.append(("PYTHONPATH injection of fractions.py", r[0] == 1 and r[1].startswith("ESCALATE refuse_uninformative")))
    shutil.copy(TOOL, os.path.join(sh, "Twostage.py"))
    r = run(good, tool=os.path.join(sh, "Twostage.py"))
    res.append(("case-renamed copy Twostage.py gives the same verdict", r[0] == 0 and r[1].startswith("HEALTHY")))
    for label, ok in res: out.append(f"   {label}: {'defeated' if ok else 'NOT defeated'}")
    out.append(f"evasion tests all defeated: {all(ok for _, ok in res)}")
    shutil.rmtree(rt)
    open(os.path.join(OUTD, "check_v2.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
main()
