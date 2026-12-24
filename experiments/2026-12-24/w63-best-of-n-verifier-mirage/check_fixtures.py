"""W63 v3 fixture check runner for best_of_n.py (stdlib). Usage: python3 -I -B check_fixtures.py --out DIR [--pin]
Runs every fixtures/*.args (one argument line each). Fixture token OUTDIR means the probe folder itself
(used by t08, where the probe folder is non-empty so --out is refused). Records exit code, stdout, stderr and
results.out. With --pin, writes DIR/pinned/<name>.out; otherwise compares against work/pinned.
--out must be a new empty folder, not this script's folder, inside it, or above it. Exit 0 all match, 1 mismatch, 2 DENY."""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
args = sys.argv[1:]
pin = "--pin" in args
args = [a for a in args if a != "--pin"]
def deny(msg, code="bad_out"):
    sys.stderr.write("DENY %s: %s\n" % (code, msg)); sys.exit(2)
if len(args) != 2 or args[0] != "--out":
    deny("usage check_fixtures.py --out DIR [--pin]", "bad_args")
OUTD = os.path.realpath(args[1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): deny("--out must not be the script folder, inside it, or above it")
if os.path.lexists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): deny("--out must be a new empty folder")

def run(argv, probe):
    shutil.rmtree(probe, ignore_errors=True)
    occupy = "OUTDIR" in argv; argv = [a for a in argv if a != "OUTDIR"]
    if occupy:
        os.makedirs(probe); open(os.path.join(probe, "occupied"), "w").close()
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(H, "best_of_n.py"), "--out", probe] + argv, capture_output=True)
    p = os.path.join(probe, "results.out")
    res = open(p, "rb").read() if os.path.exists(p) and "occupied" not in os.listdir(probe) else b""
    tb = b"Traceback" in r.stderr
    blob = ("exit=%d\n" % r.returncode).encode() + b"--stdout--\n" + r.stdout + b"--stderr--\n" + r.stderr + b"--results--\n" + res
    return blob, r.returncode, r.stdout, r.stderr, tb

def main():
    os.makedirs(OUTD)
    FX = os.path.join(H, "fixtures"); PIN = os.path.join(H, "pinned")
    if pin: os.makedirs(os.path.join(OUTD, "pinned"))
    lines = []; bad = 0; names = sorted(f for f in os.listdir(FX) if f.endswith(".args"))
    for f in names:
        argv = open(os.path.join(FX, f), encoding="utf-8").read().split()
        blob, rc, so, se, tb = run(argv, os.path.join(OUTD, "_probe"))
        tok = so.decode("ascii", "replace").split()[:1]
        info = "stdout=%s" % (tok[0] if tok else "-") if rc != 2 else se.decode("ascii", "replace").strip()
        if tb: info += " TRACEBACK"; bad += 1
        if pin:
            open(os.path.join(OUTD, "pinned", f[:-5] + ".out"), "wb").write(blob); status = "pinned"
        else:
            ref = os.path.join(PIN, f[:-5] + ".out")
            same = os.path.exists(ref) and open(ref, "rb").read() == blob
            status = "match" if same else "MISMATCH"; bad += not same
        lines.append("%-38s exit=%d %-52s %s" % (f, rc, info, status))
    shutil.rmtree(os.path.join(OUTD, "_probe"), ignore_errors=True)
    lines.append("fixtures=%d mismatches=%d" % (len(names), bad))
    with open(os.path.join(OUTD, "check_fixtures.out"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if bad else 0

sys.exit(main())
