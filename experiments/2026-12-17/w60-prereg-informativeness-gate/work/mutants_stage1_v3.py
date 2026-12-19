"""W60 v3 one-stage mutant runner for gate_v3.py (stdlib). Each mutant is one text edit written to its own folder under
--out DIR and run one at a time with python3 -I -B against the static v1 fixtures (work/fixtures) plus the three FIX-R2-4
one-stage bit fixtures (bits_stage1_m1, bits_stage1_at, bits_stage1_p1 in work/fixtures_v3), a symlink, a FIFO and a directory.
A mutant is killed when (exit code, first output line incl. the DENY code, full stdout) differs from gate_v3.py on any input.
--out must be a new empty folder (realpath), not work/ or inside it."""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
def usage(msg):
    sys.stderr.write(f"usage: mutants_stage1_v3.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(os.path.join(os.getcwd(), args[i + 1]))
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): usage("--out must not be work/ or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
FX = os.path.join(H, "fixtures"); FX3 = os.path.join(H, "fixtures_v3")
S1 = [os.path.join(FX3, n) for n in ("bits_stage1_m1.json", "bits_stage1_at.json", "bits_stage1_p1.json")]
M = [
    ("K01 bytes cap 65536 -> 65535", "MAX_BYTES = 65536", "MAX_BYTES = 65535"),
    ("K02 depth cap 3 -> 2", "MAX_DEPTH = 3", "MAX_DEPTH = 2"),
    ("K03 hypotheses cap 4 -> 3", '"hypotheses": (1, 4)', '"hypotheses": (1, 3)'),
    ("K04 units cap 256 -> 255", '"units": (1, 256)', '"units": (1, 255)'),
    ("K05 grid cap 512 -> 511", "MAX_GRID = 512", "MAX_GRID = 511"),
    ("K06 grid cap 512 -> 513", "MAX_GRID = 512", "MAX_GRID = 513"),
    ("K07 used_seeds cap 32 -> 31", '"used_seeds": (0, 32)', '"used_seeds": (0, 31)'),
    ("K08 id length 16 -> 17", "[A-Za-z0-9_-]{0,15}", "[A-Za-z0-9_-]{0,16}"),
    ("K09 int digits 9 -> 10", "0|[1-9][0-9]{0,8}", "0|[1-9][0-9]{0,9}"),
    ("K10 rational digits 24 -> 23", "(0|[1-9][0-9]{0,23})(/[1-9][0-9]{0,23})?", "(0|[1-9][0-9]{0,22})(/[1-9][0-9]{0,22})?"),
    ("K11 rational digits 24 -> 25", "(0|[1-9][0-9]{0,23})(/[1-9][0-9]{0,23})?", "(0|[1-9][0-9]{0,24})(/[1-9][0-9]{0,24})?"),
    ("K12 one-stage BIT_BUDGET 40820 -> 40819", "BIT_BUDGET = (D_MAX ** MAX_GRID).bit_length()", "BIT_BUDGET = (D_MAX ** MAX_GRID).bit_length() - 1"),
    ("S01 near_certain uses >=", 'row["working"] > bd["certain_ceiling"]', 'row["working"] >= bd["certain_ceiling"]'),
    ("S02 near_uninformative uses >=", 'row["chance"] > bd["chance_ceiling"]', 'row["chance"] >= bd["chance_ceiling"]'),
    ("S03 underpowered uses <=", 'row["working"] < bd["power_floor"]', 'row["working"] <= bd["power_floor"]'),
    ("S04 no_separation uses <=", 'row["working"] - row["half"] < bd["separation_floor"]', 'row["working"] - row["half"] <= bd["separation_floor"]'),
    ("S05 rule row not checked", 'if any(x["status"] != "ok" for x in rows + [rule])', 'if any(x["status"] != "ok" for x in rows)'),
    ("S06 hypothesis rows not checked", 'if any(x["status"] != "ok" for x in rows + [rule])', 'if any(x["status"] != "ok" for x in [rule])'),
    ("S07 unmeasured -> HEALTHY", 'return ("HOLD", "unmeasured")', 'return ("HEALTHY", "unmeasured")'),
    ("S08 expiry check removed", 'if m["as_of"] > m["expiry"]:', 'if False:'),
    ("S09 seed freshness removed", 'if m["seed"] in m["used"]: return', 'if False: return'),
    ("S10 bool accepted as int", '"int": type(x) is int', '"int": isinstance(x, int)'),
    ("S11 BOM check removed", 'if data.startswith(b"\\xef\\xbb\\xbf"):', 'if False:'),
    ("S12 duplicate-key hook removed", "object_pairs_hook=_pairs, ", ""),
    ("S13 NaN/Inf hook removed", "parse_constant=_const, ", ""),
    ("S14 tail starts at lo+1", "for j in range(lo, hi + 1)", "for j in range(lo + 1, hi + 1)"),
    ("S15 inverted check removed", 'if row["chance"] > row["half"] or row["half"] > row["working"]:', 'if False:'),
    ("S16 O_NOFOLLOW removed", "os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NONBLOCK"),
    ("S17 S_ISREG check removed", 'if not stat.S_ISREG(os.fstat(fd).st_mode): raise Deny("not_regular_file", "mode")', 'if False: raise Deny("not_regular_file", "mode")'),
    ("S18 grid check after duplicate_id", None, None),
]
def swap_grid(src):
    a = '    total = sum(h["units"] for h in hs)\n    if total > MAX_GRID: raise Deny("grid_too_large", f"{total}>{MAX_GRID}")\n'
    b = '    if len(set(h["id"] for h in hs)) != len(hs): raise Deny("duplicate_id", "hypotheses.id")\n'
    return src.replace(a + b, b + a) if a + b in src else None
def run(gate, path):
    r = subprocess.run([sys.executable, "-I", "-B", gate] + ([path] if path else []), capture_output=True, text=True)
    first = (r.stdout or r.stderr).splitlines()[:1]
    return (r.returncode, first[0] if first else "", r.stdout)
def inputs(folder):
    os.symlink(os.path.join(FX, "s01_healthy_toy.json"), os.path.join(folder, "link.json")); os.mkfifo(os.path.join(folder, "fifo"))
    os.mkdir(os.path.join(folder, "dir"))
    return [os.path.join(FX, f) for f in sorted(os.listdir(FX))] + S1 + [os.path.join(folder, n) for n in ("link.json", "fifo", "dir")]
def main():
    os.makedirs(OUTD, exist_ok=True)
    src = open(os.path.join(H, "gate_v3.py")).read()
    base_dir = os.path.join(OUTD, "base"); os.makedirs(base_dir); shutil.copy(os.path.join(H, "gate_v3.py"), base_dir)
    ins = inputs(base_dir); base = [run(os.path.join(base_dir, "gate_v3.py"), p) for p in ins]
    lines = ["== W60 v3 one-stage mutants of gate_v3.py (cap off-by-one K*, spec S*); inputs: %d static v1 fixtures + 3 one-stage bit fixtures + symlink + FIFO + directory" % (len(ins) - 6)]
    for p, b in zip(ins, base):
        if os.path.basename(p).startswith("bits_stage1"): lines.append(f"   base gate_v3.py on {os.path.basename(p)}: exit {b[0]} {b[1]}")
    killed = 0
    for i, (name, old, new) in enumerate(M):
        msrc = swap_grid(src) if old is None else (src.replace(old, new, 1) if old in src else None)
        if msrc is None: lines.append(f"   {name:40s} NOT APPLIED (edit not found)"); continue
        d = os.path.join(OUTD, f"m{i:02d}"); os.makedirs(d); open(os.path.join(d, "gate_v3.py"), "w").write(msrc)
        hit = None
        for p, b in zip(inputs(d), base):
            a = run(os.path.join(d, "gate_v3.py"), p)
            if a != b: hit = (os.path.basename(p), b[:2], a[:2]); break
        killed += hit is not None
        lines.append(f"   {name:40s} {'KILLED' if hit else 'SURVIVED'}" + (f" | {hit[0]}: {hit[1]} -> {hit[2]}" if hit else ""))
        shutil.rmtree(d)
    shutil.rmtree(base_dir)
    lines.append(f"one-stage mutants killed: {killed}/{len(M)}")
    open(os.path.join(OUTD, "mutants_stage1_v3.out"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
main()
