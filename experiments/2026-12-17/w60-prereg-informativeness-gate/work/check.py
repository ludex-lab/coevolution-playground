"""W60 feasibility checks for gate.py (stdlib). Writes fixtures/, pinned/ and check.out under --out DIR (not work/ itself).
Covers: pinned scenarios, cap table (cap-1, cap, cap+1 per cap), DENY map with dual fixtures, closed DENY set, bit budget."""
import copy, json, os, re, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H: sys.exit("usage: check.py --out DIR")
sys.path.insert(0, H); import gate as G

PARAMS = {"seed": 762603805, "used_seeds": [20261217, 51720361, 8112026], "certain_ceiling": "19/20", "power_floor": "1/2",
          "chance_ceiling": "1/20", "separation_floor": "1/5", "as_of_step": 0, "expiry_step": 1,
          "on_unmeasured": "HOLD", "on_expiry": "ESCALATE"}
def hyp(i, units, lo, hi, w, h, c): return {"id": i, "units": units, "lo": lo, "hi": hi, "working": w, "half": h, "chance": c}
def doc(hs, **pp):
    p = dict(PARAMS); p.update(pp); return {"schema": "w60-gate/1", "params": p, "hypotheses": hs}
TOY = hyp("H1", 5, 4, 5, "5/6", "31/50", "1/4")
SCEN = {
    "s01_healthy_toy": doc([TOY]),
    "s02_replay_208_h1": doc([hyp("H1", 5, 4, 5, "77/80", "7/9", "1/4")]),
    "s03_rule_row_underpowered": doc([hyp("H1", 1, 1, 1, "7/10", "1/2", "1/50"), hyp("H2", 1, 1, 1, "7/10", "1/2", "1/50")]),
    "s04_hold_unmeasured": doc([dict(TOY, half=None)]),
    "s05_expired": doc([TOY], as_of_step=2),
    "s06_seed_reused": doc([TOY], seed=20261217),
    "s07_near_uninformative": doc([hyp("H1", 5, 2, 5, "5/6", "31/50", "1/4")]),
    "s08a_boundary_certain_chance": doc([hyp("H1", 1, 1, 1, "19/20", "1/2", "1/20")]),
    "s08b_boundary_power_separation": doc([hyp("H1", 1, 1, 1, "1/2", "3/10", "1/20")]),
    "s09_inverted": doc([hyp("H1", 1, 1, 1, "3/5", "4/5", "1/20")]),
    "s10_h1_informativeness": doc([hyp("H1a", 200, 90, 110, "1/2", "11/20", "13/20"), hyp("H1b", 200, 90, 110, "1/2", "11/20", "13/20")]),
    "s11_oracle_zero_damage_18": doc([hyp("Z18", 18, 18, 18, "211/250", "211/250", "211/250")]),
    "s12_oracle_zero_damage_17": doc([hyp("Z17", 17, 17, 17, "211/250", "211/250", "211/250")]),
    "s13_oracle_208_chance": doc([hyp("C", 5, 4, 5, "1/4", "1/4", "1/4")]),
    "s14_replay_208_h1_h2": doc([hyp("H1", 5, 4, 5, "77/80", "7/9", "1/4"), hyp("H2", 5, 5, 5, "14/15", "4/5", "1/2")]),
    "s15_inverted_chance_over_half": doc([hyp("H1", 1, 1, 1, "3/5", "1/50", "1/25")]),
}
CORNER = doc([hyp("A", 256, 256, 256, "998/999", "997/999", "1/999"), hyp("B", 256, 256, 256, "998/999", "997/999", "1/999")])
def dump(d): return json.dumps(d, indent=1, sort_keys=False).encode()
def nhyp(n, units=1): return [hyp(f"H{i}", units, 0, units, "1/2", "1/2", "1/2") for i in range(1, n + 1)]
def deep(d):  # one extra nesting level inside used_seeds
    d = copy.deepcopy(d); d["params"]["used_seeds"] = [[1]]; return d
def pad(n):
    b = dump(SCEN["s01_healthy_toy"]); return b + b" " * (n - len(b))
CAPS = [  # name, cap-1 bytes, cap bytes, cap+1 bytes, expected cap+1 code, note
    ("bytes", pad(65535), pad(65536), pad(65537), "input_too_large"),
    ("depth", dump({"schema": "w60-gate/1", "params": {}, "hypotheses": []}), dump(SCEN["s01_healthy_toy"]), dump(deep(SCEN["s01_healthy_toy"])), "too_deep"),
    ("hypotheses", dump(doc(nhyp(3))), dump(doc(nhyp(4))), dump(doc(nhyp(5))), "count_cap"),
    ("units", dump(doc(nhyp(1, 255))), dump(doc(nhyp(1, 256))), dump(doc(nhyp(1, 257))), "count_cap"),
    ("grid", dump(doc([nhyp(1, 256)[0], dict(nhyp(2, 255)[1])])), dump(doc(nhyp(2, 256))),
     dump(doc(nhyp(2, 256) + [hyp("H3", 1, 0, 1, "1/2", "1/2", "1/2")])), "grid_too_large"),
    ("used_seeds", dump(doc([TOY], used_seeds=list(range(1, 32)))), dump(doc([TOY], used_seeds=list(range(1, 33)))),
     dump(doc([TOY], used_seeds=list(range(1, 34)))), "count_cap"),
    ("id_length", dump(doc([dict(TOY, id="H" * 15)])), dump(doc([dict(TOY, id="H" * 16)])), dump(doc([dict(TOY, id="H" * 17)])), "bad_id"),
    ("int_digits", dump(doc([TOY], seed=12345678)), dump(doc([TOY], seed=123456789)), dump(doc([TOY], seed=1234567890)), "bad_number"),
    ("rational_digits", dump(doc([dict(TOY, chance="1/40")])), dump(doc([dict(TOY, chance="1/400")])), dump(doc([dict(TOY, chance="1/4000")])), "bad_rational"),
]
def raw(s): return s.encode()
B = dump(SCEN["s01_healthy_toy"]).decode()
DENYS = [  # expected code, fixture name, bytes
    ("bom_rejected", "deny_bom", b"\xef\xbb\xbf" + B.encode()),
    ("bad_utf8", "deny_utf8", B.encode().replace(b'"H1"', b'"H\xff"')),
    ("duplicate_key", "deny_dupkey", raw(B.replace('"units": 5,', '"units": 5, "units": 5,'))),
    ("bad_type", "deny_bool", raw(B.replace('"units": 5', '"units": true'))),
    ("bad_type", "deny_float", raw(B.replace('"units": 5', '"units": 5.0'))),
    ("non_finite", "deny_nan", raw(B.replace('"units": 5', '"units": NaN'))),
    ("non_finite", "deny_inf", raw(B.replace('"units": 5', '"units": Infinity'))),
    ("bad_number", "deny_negative", raw(B.replace('"units": 5', '"units": -5'))),
    ("bad_json", "deny_json", raw(B[:-3])),
    ("bad_schema", "deny_schema", raw(B.replace("w60-gate/1", "w60-gate/2"))),
    ("missing_field", "deny_missing", dump({k: v for k, v in SCEN["s01_healthy_toy"].items() if k != "hypotheses"})),
    ("bad_rational", "deny_rational_float_text", dump(doc([dict(TOY, working="0.83")]))),
    ("empty_input", "deny_empty", dump(doc([]))),
    ("duplicate_id", "deny_dup_id", dump(doc([TOY, TOY]))),
    ("bad_on_unmeasured", "deny_on_unmeasured", dump(doc([TOY], on_unmeasured="HEALTHY"))),
    ("bad_on_expiry", "deny_on_expiry", dump(doc([TOY], on_expiry="HEALTHY"))),
    ("domain_error", "deny_lo_gt_hi", dump(doc([dict(TOY, lo=5, hi=4)]))),
    ("domain_error", "deny_rate_gt_1", dump(doc([dict(TOY, working="7/6")]))),
    ("unknown_key", "dual_unknown_key_and_missing", dump({"schema": "w60-gate/1", "params": PARAMS, "extra": 1})),
    ("grid_too_large", "dual_grid_and_dup_id", dump(doc([nhyp(1, 256)[0], nhyp(1, 256)[0], nhyp(1, 1)[0]]))),
    ("count_cap", "dual_count_cap_and_grid", dump(doc(nhyp(5, 128)))),
    ("bad_id", "dual_bad_id_and_rational", dump(doc([dict(TOY, id="1bad", working="0.5")]))),
    ("bad_on_unmeasured", "dual_on_unmeasured_and_domain", dump(doc([dict(TOY, lo=5, hi=4)], on_unmeasured="ESCALATE"))),
]
TABLE = ["bad_argv", "io_error", "not_regular_file", "input_too_large", "bom_rejected", "bad_utf8", "too_deep",
         "non_finite", "bad_number", "duplicate_key", "bad_json", "bad_type", "bad_schema", "unknown_key", "missing_field",
         "bad_id", "bad_rational", "empty_input", "count_cap", "grid_too_large", "duplicate_id", "bad_on_unmeasured",
         "bad_on_expiry", "domain_error", "bit_budget_exceeded"]

def run(path):
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "gate.py"), path], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr
def code_of(r): return r[2].split(":")[0].split(" ")[1] if r[0] == 2 and r[2].startswith("DENY ") else None
def one_line_deny(r): return r[0] == 2 and r[1] == "" and r[2].count("\n") == 1
def main():
    fx = os.path.join(OUTD, "fixtures"); pn = os.path.join(OUTD, "pinned")
    for d in (fx, pn): os.makedirs(d, exist_ok=True)
    out = ["== W60 gate checks (python3 -B, stdlib)", "== scenarios (pinned outputs)"]
    for name, d in SCEN.items():
        p = os.path.join(fx, name + ".json"); open(p, "wb").write(dump(d)); r = run(p)
        open(os.path.join(pn, name + ".out"), "w").write(r[1])
        out.append(f"   {name:34s} exit {r[0]} | {r[1].splitlines()[0] if r[1] else r[2].strip()}")
    p = os.path.join(fx, "bits_corner.json"); open(p, "wb").write(dump(CORNER))
    out.append("== caps: cap-1 and cap not DENY by that cap, cap+1 DENY with its own code")
    allok = True
    for name, a, b, c, code in CAPS:
        rs = []
        for tag, data in (("m1", a), ("at", b), ("p1", c)):
            p = os.path.join(fx, f"cap_{name}_{tag}.json"); open(p, "wb").write(data); rs.append(run(p))
        ok = (code_of(rs[0]) != code and rs[1][0] in (0, 1) and code_of(rs[2]) == code and one_line_deny(rs[2])
              and (name == "depth" or rs[0][0] in (0, 1)))
        allok &= ok
        note = " (cap-1 is a depth-2 doc: no valid doc has depth 2, so it is DENY missing_field, not too_deep)" if name == "depth" else ""
        out.append(f"   {name:16s} cap-1 exit {rs[0][0]}{' DENY ' + code_of(rs[0]) if code_of(rs[0]) else ''} | cap exit {rs[1][0]} | cap+1 exit {rs[2][0]} DENY {code_of(rs[2])} | ok={ok}{note}")
    out.append(f"cap table all as expected: {allok}")
    out.append("== DENY map (exit 2, empty stdout, exactly one stderr line)")
    dok = True
    for code, name, data in DENYS:
        p = os.path.join(fx, name + ".json"); open(p, "wb").write(data); r = run(p)
        ok = code_of(r) == code and one_line_deny(r); dok &= ok
        out.append(f"   {code:20s} -> {str(code_of(r)):20s} | {name}.json | ok={ok}")
    rt = os.path.join(OUTD, "rt"); os.makedirs(rt)
    os.symlink(os.path.join(fx, "s01_healthy_toy.json"), os.path.join(rt, "link.json")); os.mkfifo(os.path.join(rt, "fifo"))
    for code, label, argv in (("bad_argv", "no argument", []), ("not_regular_file", "symlink", [os.path.join(rt, "link.json")]),
                              ("not_regular_file", "fifo (no hang)", [os.path.join(rt, "fifo")]), ("not_regular_file", "directory", [rt]),
                              ("io_error", "missing file", [os.path.join(rt, "missing.json")])):
        r = subprocess.run([sys.executable, "-B", os.path.join(H, "gate.py")] + argv, capture_output=True, text=True)
        r = (r.returncode, r.stdout, r.stderr); ok = code_of(r) == code and one_line_deny(r); dok &= ok
        out.append(f"   {code:20s} -> {str(code_of(r)):20s} | {label} | ok={ok}")
    shutil.rmtree(rt)
    out.append(f"DENY map all as expected: {dok}")
    src = open(os.path.join(H, "gate.py")).read(); raised = sorted(set(re.findall(r'Deny\("([a-z0-9_]+)"', src)))
    out.append(f"== closed DENY set: codes raised in gate.py = priority table: {raised == sorted(TABLE)} ({len(TABLE)} codes)")
    G.STATS["max_bits"] = 0
    for f in sorted(os.listdir(fx)):
        try: G.run(G.validate(G.load([os.path.join(fx, f)])))
        except G.Deny: continue
    out.append("== bits: BIT_BUDGET = analytic bound (999**512).bit_length(); every P(HELD) and the rule product are checked")
    out.append(f"   analytic bound: {(999 ** 512).bit_length()}; BIT_BUDGET = {G.BIT_BUDGET}; equal: {(999 ** 512).bit_length() == G.BIT_BUDGET}")
    out.append(f"   measured worst case over all fixtures incl. bits_corner (999^512 denominators) = {G.STATS['max_bits']} bits; measured <= bound: {G.STATS['max_bits'] <= G.BIT_BUDGET}")
    open(os.path.join(OUTD, "check.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
main()
