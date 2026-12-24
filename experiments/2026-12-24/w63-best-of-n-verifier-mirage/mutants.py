"""W63 v3 mutant runner for best_of_n.py (stdlib). Usage: python3 -I -B mutants.py --out DIR
Each mutant is one text edit, written to its own folder under DIR, and run on every fixtures/*.args.
Probe outputs go to a sibling folder outside the mutant folder. Killed = (exit code, stdout, stderr incl. DENY
code, results.out) differs from best_of_n.py on any fixture.
--out must be a new empty folder, not this script's folder, inside it, or above it."""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
args = sys.argv[1:]
if len(args) != 2 or args[0] != "--out":
    sys.stderr.write("DENY bad_args: usage mutants.py --out DIR\n"); sys.exit(2)
OUTD = os.path.realpath(args[1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep):
    sys.stderr.write("DENY bad_out: --out must not be the script folder, inside it, or above it\n"); sys.exit(2)
if os.path.lexists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)):
    sys.stderr.write("DENY bad_out: --out must be a new empty folder\n"); sys.exit(2)

M = [
 ("M01 tasks cap 3000 -> 3003 (off-by-one)", "TASKS_MIN, TASKS_MAX = 3, 3000", "TASKS_MIN, TASKS_MAX = 3, 3003"),
 ("M02 tasks min 3 -> 2 (off-by-one)", "TASKS_MIN, TASKS_MAX = 3, 3000", "TASKS_MIN, TASKS_MAX = 2, 3000"),
 ("M03 seed max off-by-one", "SEED_MAX = 2 ** 32 - 1", "SEED_MAX = 2 ** 32"),
 ("M04 age cap 1000 -> 1001 (off-by-one)", "AGE_MAX = 1000", "AGE_MAX = 1001"),
 ("M05 non-ascii value accepted", 'errs.append(("non_ascii", "non-ascii value")); continue', "continue"),
 ("M06 repeated option accepted", 'errs.append(("repeated_option", k))', "seen.discard(k)"),
 ("M07 best-of-n takes the last accepted attempt", "        if row[i][1]:\n            return row[i]\n    return None", "    found = [row[i] for i in range(n) if row[i][1]]\n    return found[-1] if found else None"),
 ("M08 oracle counts any valid accepted attempt", "                if s[0]:\n                    orc += 1", "                if any(v and a for v, a in row[:n]):\n                    orc += 1"),
 ("M09 nofa null uses declared f", 'nofa = gen(rng2, o["tasks"], o["p"], o["r"], Fraction(0))', 'nofa = gen(rng2, o["tasks"], o["p"], o["r"], o["f"])'),
 ("M10 H1 bound loosened to 1/4", 'h1 >= Fraction(27, 80)', 'h1 >= Fraction(1, 4)'),
 ("M11 chance labels not permuted", "rng3.shuffle(labels)", "labels = list(labels)"),
 ("M12 tasks multiple-of-3 rule dropped", 'if opts["tasks"] % 3 != 0:', "if False:"),
 ("M13 p = 0 accepted", 'if opts["p"] == 0:', "if False:"),
 ("M14 H4 bound loosened to 0", "h4 >= Fraction(9, 80)", "h4 >= Fraction(0)"),
 ("M15 unmeasured reported HEALTHY", 'return "HOLD", "oracle_unmeasured"', 'return "HEALTHY", "oracle_unmeasured"'),
 ("M16 expiry inclusive (as-of >= expiry)", 'o["as_of"] > o["expiry"]', 'o["as_of"] >= o["expiry"]'),
 ("M17 expired returns HEALTHY", 'return o["on_expiry"], "expired"', 'return "HEALTHY", "expired"'),
 ("M18 on_expiry HEALTHY accepted", 'if v not in ("HOLD", "ESCALATE"):', 'if v not in ("HOLD", "ESCALATE", "HEALTHY"):'),
 ("M19 expiry checked before unmeasured", 'if o["oracle"] == "unmeasured":\n        return "HOLD", "oracle_unmeasured"\n    if o["as_of"] is not None', 'if o["as_of"] is not None and o["as_of"] > o["expiry"]:\n        return o["on_expiry"], "expired"\n    if o["oracle"] == "unmeasured":\n        return "HOLD", "oracle_unmeasured"\n    if False'),
 ("M20 DENY precedence reversed", "min(errs, key=lambda e: DENY_ORDER.index(e[0]))", "max(errs, key=lambda e: DENY_ORDER.index(e[0]))"),
 ("M21 expiry trio incomplete accepted", "if any(trio) and not all(trio):", "if False:"),
 ("M22 exit 1 reported as exit 0", 'return 0 if verdict == "HEALTHY" else 1', "return 0"),
]

def run(tool, argv, probe):
    shutil.rmtree(probe, ignore_errors=True)
    occupy = "OUTDIR" in argv; argv = [a for a in argv if a != "OUTDIR"]
    if occupy:
        os.makedirs(probe); open(os.path.join(probe, "occupied"), "w").close()
    r = subprocess.run([sys.executable, "-I", "-B", tool, "--out", probe] + argv, capture_output=True)
    p = os.path.join(probe, "results.out")
    res = open(p, "rb").read() if os.path.exists(p) and "occupied" not in os.listdir(probe) else b""
    return (r.returncode, r.stdout, r.stderr, res)

def main():
    os.makedirs(OUTD)
    probe = os.path.join(OUTD, "_probe")
    FX = os.path.join(H, "fixtures")
    fx = [(f, open(os.path.join(FX, f), encoding="utf-8").read().split()) for f in sorted(os.listdir(FX)) if f.endswith(".args")]
    src = open(os.path.join(H, "best_of_n.py")).read()
    base = [run(os.path.join(H, "best_of_n.py"), a, probe) for _, a in fx]
    lines = ["== W63 v3 mutants; fixtures=%d" % len(fx)]; killed = 0
    for k, (name, old, new) in enumerate(M):
        if src.count(old) != 1:
            lines.append("%-50s NOT APPLIED (pattern count %d)" % (name, src.count(old))); continue
        d = os.path.join(OUTD, "m%02d" % (k + 1)); os.makedirs(d)
        open(os.path.join(d, "best_of_n.py"), "w").write(src.replace(old, new, 1))
        hit = None
        for (f, a), b in zip(fx, base):
            m = run(os.path.join(d, "best_of_n.py"), a, probe)
            if m != b:
                hit = f; break
        if hit:
            killed += 1; lines.append("%-50s KILLED by %s" % (name, hit))
        else:
            lines.append("%-50s SURVIVED" % name)
    shutil.rmtree(probe, ignore_errors=True)
    lines.append("killed=%d/%d" % (killed, len(M)))
    with open(os.path.join(OUTD, "mutants.out"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if killed == len(M) else 1

sys.exit(main())
