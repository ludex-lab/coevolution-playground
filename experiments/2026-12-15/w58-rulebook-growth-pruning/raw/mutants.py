"""W58 mutant runner (stdlib). Applies each source mutant to a temp copy of proto.py under --out DIR, compares
killed on a change in exit code or DENY code; for non-DENY runs a stdout difference also counts. Only race-free, static-fixture mutants."""
import json, os, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H or OUTD.startswith(H + os.sep): sys.exit("usage: mutants.py --out DIR (not raw/ or inside it)")
os.makedirs(OUTD, exist_ok=True)
SRC = open(os.path.join(H, "proto.py")).read()
WORK = tempfile.mkdtemp(prefix="w58mut-", dir=OUTD); FXD = os.path.join(WORK, "fixtures"); shutil.copytree(os.path.join(H, "fixtures"), FXD)
def variant(name, out_name, f):
    d = json.load(open(os.path.join(FXD, name))); f(d); json.dump(d, open(os.path.join(FXD, out_name), "w"), indent=1)
open(os.path.join(FXD, "mut_bom_bad_utf8.json"), "wb").write(b"\xef\xbb\xbf{\"a\":\"\xff\"}")
os.symlink(os.path.join(FXD, "s1_healthy_balanced.json"), os.path.join(FXD, "@symlink"))
def run(proto, fx):
    r = subprocess.run([sys.executable, "-B", proto, os.path.join(FXD, fx)], capture_output=True, text=True)
    first = (r.stdout or r.stderr).splitlines()[:1]
    return (r.returncode, first[0] if first else "", r.stdout)
M = [
 ("M01", "dead iff last cite < w-N (off by one)", [('<= w - m["N"]]\n        n = len', '< w - m["N"]]\n        n = len')], ["s2_growth_no_sunset.json"]),
 ("M02", "dead share > threshold becomes >= (stdout-visible)", [('last["dead_share"] > m["thr"]', 'last["dead_share"] >= m["thr"]')], ["mut_share_eq_threshold.json"]),
 ("M03", "sunset never retires", [("if last <= w - m[\"N\"]: del active[r]; sun += 1", "if False: del active[r]; sun += 1")], ["s3_growth_with_sunset.json"]),
 ("M04", "citations ignored (dead judged by add week only)", [('dead = [r for r in active if (active[r]["cite"] if active[r]["cite"] is not None else active[r]["add"]) <= w - m["N"]]', 'dead = [r for r in active if active[r]["add"] <= w - m["N"]]')], ["mut_live_retire_boundary.json"]),
 ("M05", "net ignores sunset retires", [('"net": adds - rets - sun', '"net": adds - rets')], ["s3_growth_with_sunset.json"]),
 ("M06", "monotone trigger ignores zero-retire condition", [('and all(r["retires"] + r["sunset_retires"] == 0 for r in k)', '')], ["mut_monotone_with_retires.json"]),
 ("M07", "window closed check off by one", [('if m["as_of"] <= m["logged"] - 1:', 'if m["as_of"] < m["logged"] - 1:')], ["s4_hold_window_open.json"]),
 ("M08", "unmeasured (no active rules) reported HEALTHY", [('return ("HOLD", "unmeasured")', 'return ("HEALTHY", "unmeasured")')], ["s5_hold_unmeasured.json"]),
 ("M09", "on_expiry value ignored (always HOLD)", [('return (m["on_expiry"], "expired")', 'return ("HOLD", "expired")')], ["s6_expired_on_expiry_escalate.json"]),
 ("M10", "caretaker rows sorted by adds descending", [('for c in m["reg"]:', 'for c in sorted(m["reg"], key=lambda c: -sum(1 for e in m["evs"] if e["caretaker"] == c and e["kind"] == "add")):')], ["s7_label_order.json"]),
 ("M11", "bool accepted as int week", [('"int": type(x) is int,', '"int": type(x) is int or type(x) is bool,')], ["deny_bool_week.json"]),
 ("M12", "O_NOFOLLOW dropped", [("os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NONBLOCK")], ["@symlink"]),
 ("M13", "BOM check after decode", [('if data.startswith(b"\\xef\\xbb\\xbf"): raise Deny("bom_rejected")\n    try: text = data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError: raise Deny("bad_utf8")',
                                    'try: text = data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError: raise Deny("bad_utf8")\n    if data.startswith(b"\\xef\\xbb\\xbf"): raise Deny("bom_rejected")')], ["mut_bom_bad_utf8.json"]),
 ("M14", "duplicate-key hook removed", [("object_pairs_hook=_pairs, ", "")], ["deny_float_then_dup.json"]),
 ("M15", "grid_too_large removed", [("if weeks * len(rules) > MAX_GRID:", "if False:")], ["deny_grid_1025.json"]),
 ("M16", "events week-order check removed", [('raise Deny("week_order", "events not in week order")', 'noop = 0')], ["deny_week_order.json"]),
 ("M17", "quiet weeks after last event dropped (pre-D1)", [('for w in range(m["as_of"]):', 'for w in range(m["logged"]):')], ["b0_no_cites.json"]),
 ("M18", "retire_review trigger removed", [('if m["live_rets"]: return ("ESCALATE", "retire_review")', 'noop = 0')], ["s8_retire_live_review.json"]),
 ("M19", "live-retire boundary < vs <= (c > w-N becomes c >= w-N)", [('c > w - m["N"]', 'c >= w - m["N"]')], ["lb_age2.json"]),
 ("M21", "live-retire window uses K instead of dead_weeks (pre-R3)", [('c > w - m["N"]', 'c > w - m["K"]')], ["lb_age2.json", "s1_original_pattern.json"]),
 ("M20", "id_reused check removed", [('if r in seen: raise Deny("id_reused", f"{r} re-added after retire")', 'noop = 0')], ["deny_id_reused.json"]),
 ("C01", "bytes cap off by one (65536 -> 65535)", [("MAX_BYTES = 65536;", "MAX_BYTES = 65535;")], ["cap_bytes_at.json"]),
 ("C02", "depth cap off by one (3 -> 2)", [("MAX_DEPTH = 3;", "MAX_DEPTH = 2;")], ["cap_depth_at.json"]),
 ("C03", "events cap off by one (512 -> 511)", [('"events": (1, 512)', '"events": (1, 511)')], ["cap_events_at.json"]),
 ("C04", "weeks cap off by one (52 -> 51)", [('"weeks": (1, 52)', '"weeks": (1, 51)')], ["cap_weeks_at.json"]),
 ("C05", "rules cap off by one (64 -> 63)", [('"rules": (1, 64)', '"rules": (1, 63)')], ["cap_rules_at.json"]),
 ("C06", "caretakers cap off by one (3 -> 2)", [('"caretakers": (1, 3)', '"caretakers": (1, 2)')], ["cap_caretakers_at.json"]),
 ("C07", "grid cap off by one, lower (1024 -> 1023)", [("MAX_GRID = 1024", "MAX_GRID = 1023")], ["cap_grid_at.json"]),
 ("C08", "grid cap off by one, higher (1024 -> 1025)", [("MAX_GRID = 1024", "MAX_GRID = 1025")], ["deny_grid_1025.json"]),
 ("C09", "grid comparison > becomes >=", [("weeks * len(rules) > MAX_GRID", "weeks * len(rules) >= MAX_GRID")], ["cap_grid_at.json"]),
 ("C10", "int digits cap off by one ({0,3} -> {0,2})", [("{0,3})", "{0,2})")], ["cap_int_at.json"]),
 ("C11", "rational part cap off by one ({0,2} -> {0,1})", [("{0,2})", "{0,1})")], ["cap_rat_at.json"]),
 ("C12", "id length cap off by one ({0,31} -> {0,30})", [("{0,31}", "{0,30}")], ["cap_id_at.json"]),
]
lines = []; killed = 0
for mid, name, reps, fxs in M:
    src = SRC; found = True
    for o, n in reps:
        if o not in src: found = False
        src = src.replace(o, n)
    mp = os.path.join(WORK, f"proto_{mid}.py"); open(mp, "w").write(src)
    diffs = []
    for fx in fxs:
        a = run(os.path.join(H, "proto.py"), fx); b = run(mp, fx)
        if a != b: diffs.append(f"{fx}: orig {a[:2]} -> mutant {b[:2]}" + ("" if a[2] == b[2] else " (stdout differs)"))
    k = found and bool(diffs); killed += k
    lines.append(f"   {mid} {name:50s} {'KILLED' if k else 'SURVIVED'}{'' if found else ' (pattern not found)'} | " + ("; ".join(diffs) if diffs else "no change in exit code or first line"))
lines.insert(0, "== W58 spec mutants (killed on a change in exit code or DENY code; for non-DENY runs a stdout difference also counts)")
lines.append(f"spec mutants killed: {killed}/{len(M)}")
open(os.path.join(OUTD, "mutants.out"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
shutil.rmtree(WORK)
