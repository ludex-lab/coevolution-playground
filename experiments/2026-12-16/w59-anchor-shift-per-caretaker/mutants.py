"""W59 mutant runner (stdlib, race-free, static fixtures). Each mutant is killed when exit code, first output line
(DENY code for DENY runs) or full stdout differs from the original on its fixture."""
import os, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
FXIN = os.path.abspath(sys.argv[sys.argv.index("--fixtures") + 1]) if "--fixtures" in sys.argv else os.path.join(H, "fixtures")
if OUTD is None or OUTD == H: sys.exit("usage: mutants.py --out DIR [--fixtures DIR]")
SRC = open(os.path.join(H, "anchor.py")).read(); W = tempfile.mkdtemp(prefix="w59mut-", dir=OUTD)
def run(prog, fx):
    r = subprocess.run([sys.executable, "-B", prog, os.path.join(FXIN, fx)], capture_output=True, text=True)
    first = (r.stdout or r.stderr).splitlines()[:1]; return (r.returncode, first[0] if first else "", r.stdout)
M = [
 ("K01", "bytes cap 65536 -> 65535", "MAX_BYTES = 65536;", "MAX_BYTES = 65535;", "cap_bytes_at.json"),
 ("K02", "depth cap 3 -> 2", "MAX_DEPTH = 3;", "MAX_DEPTH = 2;", "cap_depth_at.json"),
 ("K03", "items cap 128 -> 127", '"items": (1, 128)', '"items": (1, 127)', "cap_items_at.json"),
 ("K04", "caretakers cap 3 -> 2", '"caretakers": (1, 3)', '"caretakers": (1, 2)', "cap_ct_at.json"),
 ("K05", "options cap 9 -> 8", '"options": (2, 9)', '"options": (2, 8)', "cap_opt_at.json"),
 ("K06", "grid cap 255 -> 254", "MAX_GRID = 255;", "MAX_GRID = 254;", "cap_grid_at.json"),
 ("K07", "grid cap 255 -> 256", "MAX_GRID = 255;", "MAX_GRID = 256;", "cap_grid_p1.json"),
 ("K08", "id length {0,31} -> {0,30}", "{0,31}", "{0,30}", "cap_id_at.json"),
 ("K09", "int digits {0,3} -> {0,2}", "[1-9][0-9]{0,3})", "[1-9][0-9]{0,2})", "cap_int_at.json"),
 ("K10", "rational numerator {0,2} -> {0,1}", "(0|[1-9][0-9]{0,2})/", "(0|[1-9][0-9]{0,1})/", "cap_rat_at.json"),
 ("S01", "control hits ignored (excess = shifted/d)", 'chk(F(s - h, d))', 'chk(F(s, d))', "s7_zero_effect_control.json"),
 ("S02", "threshold > becomes >=", 'rows[c]["excess"] > m["thr"] for c', 'rows[c]["excess"] >= m["thr"] for c', "s8_threshold_boundary.json"),
 ("S03", "caretaker rows ordered by shifted count", 'for c in m["reg"]:                       #', 'for c in sorted(m["reg"], key=lambda c: -rows[c]["s"]):  #', "s3_rate_vs_count.json"),
 ("S04", "unmeasured reported HEALTHY", 'return ("HOLD", "unmeasured")', 'return ("HEALTHY", "unmeasured")', "s4_hold_unmeasured.json"),
 ("S05", "on_expiry ignored (always HOLD)", 'return (m["on_expiry"], "expired")', 'return ("HOLD", "expired")', "s6_expired_escalate.json"),
 ("S06", "window closed check off by one", 'if m["as_of"] <= m["last"]:', 'if m["as_of"] < m["last"]:', "s5_hold_window_open.json"),
 ("S07", "bool accepted as int", '"int": type(x) is int,', '"int": type(x) is int or type(x) is bool,', "deny_bool.json"),
 ("S08", "BOM check removed", 'if data.startswith(b"\\xef\\xbb\\xbf"): raise Deny("bom_rejected")', 'noop = 0', "deny_bom.json"),
 ("S09", "duplicate-key hook removed", "object_pairs_hook=_pairs, ", "", "deny_dupkey.json"),
 ("S10", "grid check placed after duplicate_id", 'if len(items) * len(reg) > MAX_GRID: raise Deny("grid_too_large", f"{len(items)}x{len(reg)}>{MAX_GRID}")\n    if len(set(reg)) != len(reg): raise Deny("duplicate_id", "params.caretakers")',
  'if len(set(reg)) != len(reg): raise Deny("duplicate_id", "params.caretakers")\n    if len(items) * len(reg) > MAX_GRID: raise Deny("grid_too_large", f"{len(items)}x{len(reg)}>{MAX_GRID}")', "dual_grid_and_dup_caretaker.json"),
 ("D01", "depth check > becomes != (non-monotone)", 'if depth(text) > MAX_DEPTH: raise Deny("too_deep")', 'if depth(text) != MAX_DEPTH: raise Deny("too_deep")', None),
 ("G01", "integer sign accepted again", 'INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})"', 'INT_RE = re.compile(r"-?(0|[1-9][0-9]{0,3})"', "deny_int_negative.json"),
 ("G02", "rational slash made optional again", '(0|[1-9][0-9]{0,2})/[1-9]', '(0|[1-9][0-9]{0,2})/?[1-9]', "deny_rat_no_slash.json"),
 ("G03", "item id restricted to lowercase again", 'ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}"', 'ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}"', "accept_upper_id.json"),
]
ALLFX = sorted(f for f in os.listdir(FXIN) if f.endswith(".json"))
lines = ["== W59 mutants (cap off-by-one K*, spec S*, depth D*, grammar G*)"]; killed = 0
for mid, name, o, n, fx in M:
    found = o in SRC; p = os.path.join(W, f"anchor_{mid}.py"); open(p, "w").write(SRC.replace(o, n))
    if fx is None:   # sweep: the mutant is killed by the fixtures whose exit code, first line or stdout differs
        ks = [f for f in ALLFX if run(os.path.join(H, "anchor.py"), f) != run(p, f)]
        k = found and bool(ks); killed += k
        lines.append(f"   {mid} {name:42s} {'KILLED' if k else 'SURVIVED'}{'' if found else ' (pattern not found)'} | swept {len(ALLFX)} fixtures, killing fixtures: {' '.join(ks) or 'none'}")
        a = run(os.path.join(H, "anchor.py"), "cap_depth_m1.json"); b = run(p, "cap_depth_m1.json")
        lines.append(f"        cap_depth_m1.json: {a[:2]} -> {b[:2]}")
        continue
    a = run(os.path.join(H, "anchor.py"), fx); b = run(p, fx); k = found and a != b; killed += k
    lines.append(f"   {mid} {name:42s} {'KILLED' if k else 'SURVIVED'}{'' if found else ' (pattern not found)'} | {fx}: {a[:2]} -> {b[:2]}")
lines.append(f"mutants killed: {killed}/{len(M)}"); shutil.rmtree(W)
open(os.path.join(OUTD, "mutants.out"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
