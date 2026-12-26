"""W65 fixture runner for homeostasis_retro.py (stdlib). Usage: python3 -I -B check.py --out DIR [--pin]
Runs every fixtures/*.args. With --pin writes DIR/pinned/<name>.out; otherwise compares against pinned/.
--out must be a new or existing empty non-symlink folder outside the script folder. Exit 0 match, 1 mismatch, 2 DENY."""
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)
import homeostasis_retro as R


def deny(msg, code="bad_out"):
    sys.stderr.write("DENY %s: %s\n" % (code, msg))
    sys.exit(2)


def run_fixture(argv, probe):
    shutil.rmtree(probe, ignore_errors=True)
    r = subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(H, "homeostasis_retro.py"), "--out", probe] + argv,
        capture_output=True,
    )
    p = os.path.join(probe, "results.out")
    res = b""
    if os.path.exists(p):
        with open(p, "rb") as fh:
            res = fh.read()
    tb = b"Traceback" in r.stderr
    blob = (
        ("exit=%d\n" % r.returncode).encode()
        + b"--stdout--\n"
        + r.stdout
        + b"--stderr--\n"
        + r.stderr
        + b"--results--\n"
        + res
    )
    return blob, r.returncode, r.stdout, r.stderr, tb


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    pin = "--pin" in argv
    args = [a for a in argv if a != "--pin"]
    if len(args) != 2 or args[0] != "--out":
        deny("usage check.py --out DIR [--pin]", "bad_args")
    raw_out = args[1]
    try:
        R.validate_out_dir(raw_out, H)
    except R.Deny as d:
        deny(d.detail, d.code)
    out_dir = os.path.realpath(raw_out)
    os.makedirs(out_dir, exist_ok=True)
    fx_dir = os.path.join(H, "fixtures")
    pin_dir = os.path.join(H, "pinned")
    if pin:
        os.makedirs(os.path.join(out_dir, "pinned"), exist_ok=True)
    lines = []
    bad = 0
    names = sorted(f for f in os.listdir(fx_dir) if f.endswith(".args"))
    for f in names:
        with open(os.path.join(fx_dir, f), encoding="utf-8") as fh:
            f_argv = fh.read().split()
        blob, rc, so, se, tb = run_fixture(f_argv, os.path.join(out_dir, "_probe"))
        tok = so.decode("ascii", "replace").split()[:1]
        info = "stdout=%s" % (tok[0] if tok else "-") if rc != 2 else se.decode("ascii", "replace").strip()
        if tb:
            info += " TRACEBACK"
            bad += 1
        if pin:
            with open(os.path.join(out_dir, "pinned", f[:-5] + ".out"), "wb") as fh:
                fh.write(blob)
            status = "pinned"
        else:
            ref = os.path.join(pin_dir, f[:-5] + ".out")
            same = False
            if os.path.exists(ref):
                with open(ref, "rb") as fh:
                    same = fh.read() == blob
            status = "match" if same else "MISMATCH"
            bad += not same
        lines.append("%-34s exit=%d %-48s %s" % (f, rc, info, status))
    shutil.rmtree(os.path.join(out_dir, "_probe"), ignore_errors=True)
    lines.append("fixtures=%d mismatches=%d" % (len(names), bad))
    with open(os.path.join(out_dir, "check.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
