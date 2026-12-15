"""LOW-2: fd-based regular-file open; NUL path; path-swap race."""
import os, socket, subprocess, sys, tempfile, threading, unittest
from w56_common import HERE, FX, QUICK, cli
import proto

SCEN = os.path.join(FX, "scen_a_robust.json")


def code_of(path):
    try:
        proto.read_capped(path)
        return "data"
    except proto.Deny as d:
        return d.code
    except Exception as e:  # an uncaught error is a test failure, reported by name
        return "uncaught:" + type(e).__name__


def race_main():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "x.json")
        reg = os.path.join(td, "reg.json")
        with open(reg, "wb") as fh:
            fh.write(b"{}")
        stop = []

        def flip():
            k = 0
            while not stop:
                try:
                    if os.path.lexists(p):
                        if os.path.isdir(p) and not os.path.islink(p):
                            os.rmdir(p)
                        else:
                            os.unlink(p)
                    m = k % 4
                    if m == 0:
                        with open(p, "wb") as fh:
                            fh.write(b"{}")
                    elif m == 1:
                        os.mkfifo(p)
                    elif m == 2:
                        os.symlink(reg, p)
                    else:
                        os.mkdir(p)
                except OSError:
                    None
                k += 1

        t = threading.Thread(target=flip)
        t.start()
        bad = 0
        try:
            for _ in range(4000):
                c = code_of(p)
                if c.startswith("uncaught"):
                    bad += 1
        finally:
            stop.append(1)
            t.join()
        print("race uncaught=%d" % bad)


class TestLow2(unittest.TestCase):
    def check(self, path, code):
        rc, so, se = cli(path, timeout=5)
        self.assertEqual((rc, so, se), (2, b"", ("DENY %s: %s\n" % (code, proto.DETAIL[code])).encode()), path)

    def test_file_kinds(self):
        with tempfile.TemporaryDirectory() as td:
            j = lambda n: os.path.join(td, n)
            os.mkfifo(j("fifo"))
            os.mkdir(j("dir"))
            os.symlink(SCEN, j("ln_file"))
            os.symlink(j("dir"), j("ln_dir"))
            os.symlink("/dev/zero", j("ln_zero"))
            big = j("big.json")
            with open(big, "wb") as fh:
                fh.write(b" " * 70000)
            os.symlink(big, j("ln_big"))
            s = socket.socket(socket.AF_UNIX)
            s.bind(j("sock"))
            try:
                for n in ("fifo", "dir", "ln_file", "ln_dir", "ln_zero", "ln_big"):
                    self.check(j(n), "not_regular_file")
                self.check("/dev/zero", "not_regular_file")
                self.check(j("sock"), "io_error")
                self.check(j("missing.json"), "io_error")
            finally:
                s.close()
            rc, so, se = cli(SCEN, timeout=5)
            self.assertEqual(rc, 0)

    def test_nul_path_in_process(self):
        self.assertEqual(code_of("fixtures\x00x.json"), "io_error")

    def test_no_path_based_stat(self):
        saved = (proto.os.stat, proto.os.lstat)

        def boom(*a, **k):
            raise AssertionError("path-based stat used")
        proto.os.stat = proto.os.lstat = boom
        try:
            got = code_of(SCEN)
        finally:
            proto.os.stat, proto.os.lstat = saved
        self.assertEqual(got, "data")

    def test_path_swap_race(self):
        if QUICK:
            self.skipTest("quick mode")
        r = subprocess.run([sys.executable, "-B", "-c", "import test_low2; test_low2.race_main()"], cwd=HERE,
                           capture_output=True, timeout=120)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b"race uncaught=0\n")


if __name__ == "__main__":
    unittest.main()
