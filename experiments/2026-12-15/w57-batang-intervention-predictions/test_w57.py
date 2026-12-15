"""W57 unittest (stdlib only). Run from this folder: python3 -B -m unittest"""
import contextlib, glob, io, os, re, shutil, subprocess, sys, tempfile, types, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
PROTO = os.path.join(RAW, "proto.py")
FD_CHECK, PATH_CHECK = "stat.S_ISREG(os.fstat(fd).st_mode)", "stat.S_ISREG(os.stat(path).st_mode)"


def rd(path, mode="r"):
    with open(path, mode) as f:
        return f.read()


def wr(path, data):
    with open(path, "wb") as f:
        f.write(data)


def cli(*args):
    r = subprocess.run([sys.executable, "-B", PROTO] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def swap_run(src, kind):
    """Run main() in-process; replace the input path right after os.open returns (the S12 window)."""
    good = rd(os.path.join(RAW, "fixtures", "s1_healthy.json"), "rb")
    with tempfile.TemporaryDirectory(dir=HERE, prefix="run.") as d:
        p = os.path.join(d, "in.json")
        if kind == "A":
            wr(p, good)
            def swap():
                f = os.path.join(d, "f"); os.mkfifo(f); os.replace(f, p)
        else:
            os.mkfifo(p)
            def swap():
                w = os.open(p, os.O_WRONLY | os.O_NONBLOCK); os.write(w, good); os.close(w)
                r = os.path.join(d, "r"); wr(r, good); os.replace(r, p)
        mod = types.ModuleType("proto_" + kind); exec(compile(src, "proto_" + kind, "exec"), mod.__dict__)
        real = os.open; fired = []
        def hooked(q, flags, *a, **k):
            fd = real(q, flags, *a, **k)
            if q == p and not fired:
                fired.append(1); swap()
            return fd
        out, err = io.StringIO(), io.StringIO(); os.open = hooked
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = mod.main([p])
        finally:
            os.open = real
        return rc, (out.getvalue() or err.getvalue()).split("\n")[0].split(":")[0]


class Pinned(unittest.TestCase):
    def test_pinned_outputs(self):
        exits = {"s1_healthy": 0, "s2_escalate_method_review": 1, "s3_hold_unmeasured": 1, "s4_hold_window_open": 1,
                 "s5_expired_on_expiry_escalate": 1, "s6_goodhart_tiny": 0, "s7_boundary_gap_equals_tol": 0, "h4_rate_order_differs": 1}
        for name, code in exits.items():
            rc, out, err = cli(os.path.join(RAW, "fixtures", name + ".json"))
            self.assertEqual(rc, code, name)
            self.assertEqual(out, rd(os.path.join(RAW, "pinned", name + ".out")), name)
            self.assertEqual(err, "", name)

    def test_caretaker_rows_in_label_order(self):
        out = cli(os.path.join(RAW, "fixtures", "h4_rate_order_differs.json"))[1]
        self.assertEqual(re.findall(r"^caretaker (C\d)", out, re.M), ["C1", "C2", "C3"])


class Deny(unittest.TestCase):
    def test_every_deny_fixture_is_one_stderr_line(self):
        fx = sorted(glob.glob(os.path.join(RAW, "fixtures", "deny_*.json")))
        self.assertGreater(len(fx), 30)
        for f in fx:
            rc, out, err = cli(f)
            self.assertEqual((rc, out), (2, ""), f)
            self.assertEqual(err.count("\n"), 1, f)
            self.assertTrue(err.startswith("DENY "), f)
            self.assertNotIn("Traceback", err, f)

    def test_stage6_position_order(self):
        want = {"stage6_nested_dup_before_nan": "duplicate_key", "stage6_negative_before_nan": "bad_number",
                "stage6_syntax_before_dup": "bad_json", "stage6_nested_dup_before_negative": "duplicate_key"}
        for name, code in want.items():
            rc, out, err = cli(os.path.join(RAW, "stage6", name + ".json"))
            self.assertEqual((rc, out, err.split(":")[0]), (2, "", "DENY " + code), name)

    def test_anchor(self):
        f = os.path.join(RAW, "fixtures", "anchor_match_input.json")
        self.assertEqual(cli(f, "--expect-count", "8")[0], 0)
        self.assertEqual(cli(f, "--expect-count", "9")[2].split(":")[0], "DENY truncated")
        self.assertEqual(cli(f, "--expect-count", "08")[2].split(":")[0], "DENY bad_argv")


class OpenTimeSwap(unittest.TestCase):
    def test_fd_check_kills_s12_both_ways(self):
        src = rd(PROTO)
        self.assertEqual(src.count(FD_CHECK), 1)
        self.assertEqual(src.splitlines()[52].strip().split(":")[0], "if not " + FD_CHECK)
        mut = src.replace(FD_CHECK, PATH_CHECK)
        self.assertEqual(swap_run(src, "A"), (0, "HEALTHY all_decided"))
        self.assertEqual(swap_run(mut, "A"), (2, "DENY not_regular_file"))
        self.assertEqual(swap_run(src, "B"), (2, "DENY not_regular_file"))
        self.assertEqual(swap_run(mut, "B"), (0, "HEALTHY all_decided"))


class Hygiene(unittest.TestCase):
    def test_no_bytecode_and_modes(self):
        for dp, dns, fns in os.walk(HERE):
            self.assertNotIn("__pycache__", dns)
            for fn in fns:
                self.assertFalse(fn.endswith(".pyc"), fn)

    def test_stem_gate_zero(self):
        files = [os.path.join(dp, f) for dp, _, fs in os.walk(HERE) for f in fs if f != "banned_stems.txt" and not dp.startswith(os.path.join(HERE, "run."))]
        r = subprocess.run([sys.executable, "-B", os.path.join(RAW, "stem_scan.py")] + files, capture_output=True, text=True)
        bad = [l for l in r.stdout.splitlines() if not l.endswith(" 0")]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
