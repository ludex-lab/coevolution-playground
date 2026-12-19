"""W60 v4 mutant runner for twostage_v4.py (stdlib). Each mutant is one text edit written to its own folder under --out DIR and
run one at a time with python3 -I -B against the static fixtures_v4 (fixtures_v3 copies plus the v4 single-clause, null and interval fixtures) plus a symlink, a FIFO and a directory made in its folder.
Killed = (exit code, first output line incl. DENY code, full stdout) differs from twostage_v4.py on any input.
--out must be a new or empty folder (realpath), not work/ or inside it."""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: mutants_v4.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): usage("--out must not be work/ or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new or empty folder")
FX = os.path.join(H, "fixtures_v4")
M = [
    ("K01 bytes cap 65536 -> 65535", "MAX_BYTES = 65536", "MAX_BYTES = 65535"),
    ("K02 depth cap 4 -> 3", "MAX_DEPTH = 4", "MAX_DEPTH = 3"),
    ("K03 hypotheses cap 4 -> 3", '"hypotheses": (1, 4)', '"hypotheses": (1, 3)'),
    ("K04 units cap 16 -> 15", '"units": (1, 16)', '"units": (1, 15)'),
    ("K05 pilot cap 512 -> 511", '"pilot": (1, 512)', '"pilot": (1, 511)'),
    ("K06 reps cap 256 -> 255", '"reps": (1, 256)', '"reps": (1, 255)'),
    ("K07 grid cap 1023 -> 1022", "MAX_GRID = 1023", "MAX_GRID = 1022"),
    ("K08 grid cap 1023 -> 1024", "MAX_GRID = 1023", "MAX_GRID = 1024"),
    ("K09 used_seeds cap 32 -> 31", 'len(p["used_seeds"]) > 32', 'len(p["used_seeds"]) > 31'),
    ("K10 id length 16 -> 17", "[A-Za-z0-9_-]{0,15}", "[A-Za-z0-9_-]{0,16}"),
    ("K11 int digits 9 -> 10", "0|[1-9][0-9]{0,8}", "0|[1-9][0-9]{0,9}"),
    ("K12 rational digits 26 -> 25", "[0-9]{0,25}", "[0-9]{0,24}"),
    ("K13 BIT_BUDGET - 1", "BIT_BUDGET = (D_MAX ** MAX_EXP).bit_length()", "BIT_BUDGET = (D_MAX ** MAX_EXP).bit_length() - 1"),
    ("S01 underpowered uses <=", 'row["working"] < bd["power_floor"]', 'row["working"] <= bd["power_floor"]'),
    ("S02 rule row not checked", 'any(x["status"] != "ok" for x in rows + [rule])', 'any(x["status"] != "ok" for x in rows)'),
    ("S03 unmeasured -> HEALTHY", 'return ("HOLD", "unmeasured")', 'return ("HEALTHY", "unmeasured")'),
    ("S04 expiry check removed", 'if m["as_of"] > m["expiry"]:', 'if False:'),
    ("S05 lab seed list ignored", '"used": LAB_USED_SEEDS | set(p["used_seeds"])', '"used": set(p["used_seeds"])'),
    ("S06 pilot spread ignored (point rate)", "num += comb(m, c) * a ** c * (b - a) ** (m - c) * win", "num += (pd ** R * b ** m if c == m else 0) * win"),
    ("S07 window shifted by one", "lo = max(_ceil(R * (gc - tol)), 0); hi", "lo = max(_ceil(R * (gc - tol)), 0) + 1; hi"),
    ("S08 prediction uses p not c/m", 'unit_held(h["units"], h["lo"], h["hi"], F(c, m))', 'unit_held(h["units"], h["lo"], h["hi"], p)'),
    ("S09 bool accepted as int", '"int": type(x) is int', '"int": isinstance(x, int)'),
    ("S10 BOM check removed", 'if data.startswith(b"\\xef\\xbb\\xbf"):', 'if False:'),
    ("S11 duplicate-key hook removed", "object_pairs_hook=_pairs, ", ""),
    ("S12 NaN/Inf hook removed", "parse_constant=_const, ", ""),
    ("S13 O_NOFOLLOW removed", "os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NONBLOCK"),
    ("S14 S_ISREG check removed", 'if not stat.S_ISREG(os.fstat(fd).st_mode): raise Deny("not_regular_file", "mode")', 'if False: raise Deny("not_regular_file", "mode")'),
    ("S15 grid check after duplicate_id", None, None),
    ("S16 scenario structure check removed", '            if bad: raise Deny("scenario_mismatch", h["id"])\n', ""),
    ("B1 drop working.pilot = working.main", 'bad = w["pilot"][e] != w["main"][e] or c', 'bad = c'),
    ("B2 drop chance.main = working.main", ' or c["main"][e] != w["main"][e]', ''),
    ("B3 drop chance.pilot = CHANCE_PILOT", ' or c["pilot"][e] != CHANCE_PILOT', ''),
    ("B4 drop half.pilot = working.pilot", 'bad = bad or hf["pilot"][e] != w["pilot"][e] or hf', 'bad = bad or hf'),
    ("B5 drop half.main = working.main + delta", ' or hf["main"][e] != w["main"][e] + HALF_DELTA', ''),
    ("B9 half null skips every clause", '        if r["working"] is None or r["chance"] is None: raise Deny("scenario_mismatch", h["id"])\n',
     '        if r["working"] is None or r["chance"] is None: raise Deny("scenario_mismatch", h["id"])\n        if r["half"] is None: continue\n'),
    ("B10 null working/chance check removed", '        if r["working"] is None or r["chance"] is None: raise Deny("scenario_mismatch", h["id"])\n', ''),
    ("I1 clauses checked at the low end only", 'for e in (0, 1):   # FIX-R3-4: both ends', 'for e in (0,):   # FIX-R3-4: both ends'),
    ("I2 clauses checked at the high end only", 'for e in (0, 1):   # FIX-R3-4: both ends', 'for e in (1,):   # FIX-R3-4: both ends'),
    ("I3 rounding_unstable never raised", 'if v != v_hi: v = ("ESCALATE", "rounding_unstable")', 'if False: v = ("ESCALATE", "rounding_unstable")'),
]
def swap_grid(src):
    a = '    grid = len(hs) * p["pilot_size"]\n    if grid > MAX_GRID: raise Deny("grid_too_large", f"{grid}>{MAX_GRID}")\n'
    b = '    if len(set(h["id"] for h in hs)) != len(hs): raise Deny("duplicate_id", "hypotheses.id")\n'
    return src.replace(a + b, b + a) if a + b in src else None
def run(tool, path):
    r = subprocess.run([sys.executable, "-I", "-B", tool, path], capture_output=True, text=True)
    first = (r.stdout or r.stderr).splitlines()[:1]
    return (r.returncode, first[0] if first else "", r.stdout)
def inputs(folder):
    os.symlink(os.path.join(FX, "v2s02_healthy_small.json"), os.path.join(folder, "link.json")); os.mkfifo(os.path.join(folder, "fifo"))
    os.mkdir(os.path.join(folder, "dir"))
    return [os.path.join(FX, f) for f in sorted(os.listdir(FX))] + [os.path.join(folder, n) for n in ("link.json", "fifo", "dir")]
def main():
    os.makedirs(OUTD, exist_ok=True)
    src = open(os.path.join(H, "twostage_v4.py")).read()
    base_dir = os.path.join(OUTD, "base"); os.makedirs(base_dir); shutil.copy(os.path.join(H, "twostage_v4.py"), base_dir)
    ins = inputs(base_dir); base = [run(os.path.join(base_dir, "twostage_v4.py"), p) for p in ins]
    lines = [f"== W60 v4 mutants (cap off-by-one K*, spec S*); inputs: {len(ins) - 3} static fixtures_v4 + symlink + FIFO + directory"]
    killed = 0
    for i, (name, old, new) in enumerate(M):
        msrc = swap_grid(src) if old is None else (src.replace(old, new, 1) if old in src else None)
        if msrc is None: lines.append(f"   {name:40s} NOT APPLIED (edit not found)"); continue
        d = os.path.join(OUTD, f"m{i:02d}"); os.makedirs(d); open(os.path.join(d, "twostage_v4.py"), "w").write(msrc)
        hit = None
        for p, b in zip(inputs(d), base):
            a = run(os.path.join(d, "twostage_v4.py"), p)
            if a != b: hit = (os.path.basename(p), b[:2], a[:2]); break
        killed += hit is not None
        lines.append(f"   {name:40s} {'KILLED' if hit else 'SURVIVED'}" + (f" | {hit[0]}: {hit[1]} -> {hit[2]}" if hit else ""))
        shutil.rmtree(d)
    shutil.rmtree(base_dir)
    lines.append(f"mutants killed: {killed}/{len(M)}")
    open(os.path.join(OUTD, "mutants_v4.out"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
main()
