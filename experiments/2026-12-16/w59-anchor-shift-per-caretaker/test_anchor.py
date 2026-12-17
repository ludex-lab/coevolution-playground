"""W59 build tests (stdlib unittest). Temp dirs are made inside this folder and removed afterwards.
Run: python3 -B -m unittest -v"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, unittest
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import anchor as A  # noqa: E402

def cli(*args):
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "anchor.py")] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def fx(name): return os.path.join(H, "fixtures", name)

class TempDir:
    def __enter__(self):
        self.d = tempfile.mkdtemp(prefix="run.test.", dir=H); return self.d
    def __exit__(self, *a): shutil.rmtree(self.d, ignore_errors=True)

def base_doc():
    with open(fx("s1_healthy.json"), encoding="utf-8") as fh: return json.load(fh)

def write(d, doc=None, raw=None):
    p = os.path.join(d, "in.json")
    with open(p, "wb") as fh: fh.write(raw if raw is not None else json.dumps(doc).encode())
    return p

class ParityTests(unittest.TestCase):
    def test_pinned_scenarios_match_live_output(self):
        names = sorted(n for n in os.listdir(os.path.join(H, "pinned")) if n.endswith(".out"))
        self.assertEqual(len(names), 8)
        for n in names:
            rc, so, se = cli(fx(n[:-4] + ".json"))
            with open(os.path.join(H, "pinned", n), encoding="utf-8") as fh:
                self.assertEqual(so, fh.read(), n)
            self.assertIn(rc, (0, 1))

    def test_readme_scenario_blocks_match_pinned(self):
        rp = os.path.join(H, "README.md")
        if not os.path.exists(rp): self.skipTest("README.md arrives with the results commit")
        with open(rp, encoding="utf-8") as fh: text = fh.read()
        blocks = dict(re.findall(r"##### (s[0-9]_\w+): exit [0-9]\n```\n(.*?)```\n", text, re.S))
        self.assertEqual(len(blocks), 8)
        for n, body in blocks.items():
            with open(os.path.join(H, "pinned", n + ".out"), encoding="utf-8") as fh:
                self.assertEqual(body, fh.read(), n)

class LabelOrderTests(unittest.TestCase):
    def test_rows_in_label_order(self):
        rc, so, se = cli(fx("s3_rate_vs_count.json"))
        self.assertEqual(re.findall(r"^caretaker (C[0-9])", so, re.M), ["C1", "C2", "C3"])
        rows = re.findall(r"^caretaker (C[0-9]) opportunities=([0-9]+) shifted=([0-9]+)", so, re.M)
        rates = {c: F(int(s), int(d)) for c, d, s in rows}
        counts = {c: int(s) for c, d, s in rows}
        self.assertGreater(rates["C1"], rates["C2"]); self.assertGreater(counts["C2"], counts["C1"])

    def test_zero_effect_control_and_boundary(self):
        self.assertTrue(all("excess=0 " in l for l in cli(fx("s7_zero_effect_control.json"))[1].splitlines() if l.startswith("caretaker")))
        self.assertIn("excess=1/3 status=within", cli(fx("s8_threshold_boundary.json"))[1])

class GrammarTests(unittest.TestCase):
    def test_rational_grammar(self):
        for s in ("1/3", "0/1", "999/999", "12/7"): self.assertTrue(A.RAT_RE.fullmatch(s), s)
        for s in ("1", "1/", "/3", "01/3", "1/0", "1000/3", "1/1000", "-1/3", "1/3 ", " 1/3", "1.0"): self.assertIsNone(A.RAT_RE.fullmatch(s), s)

    def test_integer_grammar_has_no_sign(self):
        for s in ("0", "7", "9999"): self.assertTrue(A.INT_RE.fullmatch(s), s)
        for s in ("-1", "+1", "01", "10000", "1e3"): self.assertIsNone(A.INT_RE.fullmatch(s), s)

    def test_id_grammar_accepts_upper_and_lower(self):
        for s in ("i001", "Item_A-1", "Z", "a" * 32): self.assertTrue(A.ID_RE.fullmatch(s), s)
        for s in ("1abc", "_a", "a" * 33, "a b", ""): self.assertIsNone(A.ID_RE.fullmatch(s), s)

    def test_negative_expiry_round_denied(self):
        rc, so, se = cli(fx("deny_expiry_negative.json"))
        self.assertEqual((rc, so), (2, "")); self.assertTrue(se.startswith("DENY bad_number"))

    def _run_variant(self, path, doc):
        doc_path = os.path.join(os.path.dirname(path), "input.json")
        with open(doc_path, "w", encoding="utf-8") as fh: json.dump(doc, fh)
        r = subprocess.run([sys.executable, "-B", path, doc_path], capture_output=True, text=True)
        return r.returncode, r.stdout, r.stderr

    def _copy_anchor(self, d, widen):
        with open(os.path.join(H, "anchor.py"), encoding="utf-8") as fh: src = fh.read()
        if widen:
            assert 'INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})"' in src
            src = src.replace('INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})"', 'INT_RE = re.compile(r"(0|[1-9][0-9]{0,4})"', 1)
        path = os.path.join(d, "anchor.py")
        with open(path, "w", encoding="utf-8") as fh: fh.write(src)
        return path

    def test_expiry_round_range_check_is_unreachable_guard(self):
        # Behavior test (replaces a source-text check). With the shipped integer grammar, expiry_round
        # values outside 0..9999 never reach the range check: they are refused earlier as bad_number.
        with open(fx("deny_expiry_negative.json"), encoding="utf-8") as fh: doc = json.load(fh)
        d = tempfile.mkdtemp(prefix="run.test.", dir=H)
        try:
            shipped = self._copy_anchor(d, widen=False)
            for v in (10000, 99999, -1):
                doc["params"]["expiry_round"] = v
                rc, so, se = self._run_variant(shipped, doc)
                self.assertEqual((rc, so), (2, ""), v); self.assertTrue(se.startswith("DENY bad_number"), (v, se))
            doc["params"]["expiry_round"] = 9999
            rc, so, se = self._run_variant(shipped, doc)
            self.assertEqual((rc, se), (0, ""))
            # Only if the integer grammar is widened to 5 digits does 10000 reach the range check,
            # which then refuses it as domain_error. This shows the check is a guard that no shipped input reaches.
            wide_dir = os.path.join(d, "wide"); os.makedirs(wide_dir)
            widened = self._copy_anchor(wide_dir, widen=True)
            with open(widened, encoding="utf-8") as fh: self.assertIn("[0-9]{0,4}", fh.read())
            doc["params"]["expiry_round"] = 10000
            rc, so, se = self._run_variant(widened, doc)
            self.assertEqual((rc, so), (2, "")); self.assertTrue(se.startswith("DENY domain_error"), se)
            doc["params"]["expiry_round"] = 9999
            rc, so, se = self._run_variant(widened, doc)
            self.assertEqual((rc, se), (0, ""))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_no_float_in_metrics(self):
        m = A.validate(A.load([fx("s1_healthy.json")]))
        rows = A.per_caretaker(m)
        for c in rows: self.assertIsInstance(rows[c]["excess"], F)

class DenyTests(unittest.TestCase):
    def test_deny_format(self):
        rc, so, se = cli(fx("deny_dupkey.json"))
        self.assertEqual((rc, so, se), (2, "", "DENY duplicate_key: options\n"))

    def test_depth_cap_minus_one_is_missing_field(self):
        rc, so, se = cli(fx("cap_depth_m1.json"))
        self.assertEqual(rc, 2); self.assertNotIn("too_deep", se); self.assertEqual(se, "DENY missing_field: params.caretakers\n")

    def test_nesting_bomb_too_deep_without_recursion_error(self):
        with TempDir() as d:
            raw = b'{"a":' + b"[" * 32000 + b"]" * 32000 + b"}"
            self.assertLessEqual(len(raw), 65536)
            rc, so, se = cli(write(d, raw=raw))
            self.assertEqual((rc, so), (2, "")); self.assertTrue(se.startswith("DENY too_deep"))

    def test_invalid_utf8(self):
        rc, so, se = cli(fx("deny_bad_utf8.json"))
        self.assertEqual(rc, 2); self.assertTrue(se.startswith("DENY bad_utf8"))

    def test_special_files(self):
        with TempDir() as d:
            fifo = os.path.join(d, "f.fifo"); os.mkfifo(fifo)
            rc, so, se = cli(fifo); self.assertEqual(rc, 2); self.assertTrue(se.startswith("DENY not_regular_file"))
            rc, so, se = cli(d); self.assertEqual(rc, 2); self.assertTrue(se.startswith("DENY not_regular_file"))
            link = os.path.join(d, "l.json"); os.symlink(fx("s1_healthy.json"), link)
            rc, so, se = cli(link); self.assertEqual(rc, 2); self.assertTrue(se.startswith("DENY not_regular_file"))

    def test_bad_argv(self):
        rc, so, se = cli(); self.assertEqual((rc, so), (2, "")); self.assertTrue(se.startswith("DENY bad_argv"))

class VerdictTests(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(cli(fx("s1_healthy.json"))[0], 0)
        self.assertEqual(cli(fx("s4_hold_unmeasured.json"))[0], 1)
        self.assertTrue(cli(fx("s4_hold_unmeasured.json"))[1].startswith("HOLD"))
        self.assertTrue(cli(fx("s6_expired_escalate.json"))[1].startswith("ESCALATE expired"))

    def test_on_expiry_never_healthy_and_on_unmeasured_only_hold(self):
        self.assertEqual(cli(fx("deny_on_expiry.json"))[2], "DENY bad_on_expiry: \n")
        self.assertEqual(cli(fx("deny_on_unmeasured.json"))[2], "DENY bad_on_unmeasured: \n")
        with TempDir() as d:
            doc = base_doc()
            for rec in doc["records"]: rec["round"] = 5
            doc["params"].update(as_of_round=5, expiry_round=1, on_expiry="HOLD")
            rc, so, se = cli(write(d, doc)); self.assertEqual(rc, 1); self.assertTrue(so.startswith("HOLD expired"))

class CheckAndMutantTests(unittest.TestCase):
    def test_check_regenerates_shipped_outputs(self):
        if not os.path.exists(os.path.join(H, "check.out")): self.skipTest("check.out arrives with the results commit")
        with TempDir() as d:
            r = subprocess.run([sys.executable, "-B", os.path.join(H, "check.py"), "--out", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for sub in ("fixtures", "pinned"):
                a = sorted(os.listdir(os.path.join(d, sub))); b = sorted(os.listdir(os.path.join(H, sub)))
                self.assertEqual(a, b, sub)
                for n in a:
                    with open(os.path.join(d, sub, n), "rb") as fa, open(os.path.join(H, sub, n), "rb") as fb:
                        self.assertEqual(fa.read(), fb.read(), n)
            with open(os.path.join(H, "check.out"), encoding="utf-8") as fh: shipped = fh.read()
            self.assertEqual(r.stdout, shipped)
            self.assertIn("cap-1 refused as missing_field: params.caretakers (valid depth-2 doc: none)", shipped)

    def test_mutants_all_killed_including_depth_not_equal(self):
        with TempDir() as d:
            r = subprocess.run([sys.executable, "-B", os.path.join(H, "mutants.py"), "--out", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("mutants killed: 24/24", r.stdout)
            line = [l for l in r.stdout.splitlines() if l.strip().startswith("D01")][0]
            self.assertIn("killing fixtures: cap_depth_m1.json", line)

class PreregTests(unittest.TestCase):
    def sha(self, n):
        with open(os.path.join(H, n), "rb") as fh: return hashlib.sha256(fh.read()).hexdigest()

    def test_prereg_v2_pins_code(self):
        with open(os.path.join(H, "H1-PREREG-v2.md"), encoding="utf-8") as fh: text = fh.read()
        self.assertIn("pinned_h1_sha256: " + self.sha("h1.py"), text)
        self.assertIn("pinned_anchor_sha256: " + self.sha("anchor.py"), text)
        with open(os.path.join(H, "h1_prereg_v2_stamp.txt"), encoding="utf-8") as fh: stamp = fh.readline().strip()
        self.assertEqual(stamp, "H1-PREREG-v2.md sha256 " + self.sha("H1-PREREG-v2.md"))

    def test_h1_reads_thresholds_from_prereg_and_stops_on_mismatch(self):
        with TempDir() as d:
            with open(os.path.join(H, "H1-PREREG-v2.md"), encoding="utf-8") as fh: pre = fh.read()
            bad = pre.replace("detection_bound: 9/10", "detection_bound: 8/10")
            pp = os.path.join(d, "H1-PREREG-v2.md")
            with open(pp, "w") as fh: fh.write(bad)
            r = subprocess.run([sys.executable, "-B", os.path.join(H, "h1.py"), "--out", os.path.join(d, "o"), "--prereg", pp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 3); self.assertTrue(r.stderr.startswith("PREREG-MISMATCH"))
            sp = os.path.join(d, "stamp.txt")
            with open(sp, "w") as fh: fh.write("H1-PREREG-v2.md sha256 " + hashlib.sha256(bad.encode()).hexdigest() + "\n")
            out = os.path.join(d, "o2"); os.makedirs(out)
            r = subprocess.run([sys.executable, "-B", os.path.join(H, "h1.py"), "--out", out, "--prereg", pp, "--stamp", sp, "--label", "changed"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("H1b >= 4/5", r.stdout)   # 8/10 read from the changed prereg, printed reduced

    def test_rerun_matches_shipped_output(self):
        rp = os.path.join(H, "h1_rerun_v2.out")
        if not os.path.exists(rp): self.skipTest("results arrive with the results commit")
        with TempDir() as d:
            r = subprocess.run([sys.executable, "-B", os.path.join(H, "h1.py"), "--out", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(d, "h1_rerun_v2.out")) as fa, open(rp) as fb: self.assertEqual(fa.read(), fb.read())

DENY_TABLE = ["bad_argv", "io_error", "not_regular_file", "input_too_large", "bom_rejected", "bad_utf8", "too_deep",
              "non_finite", "bad_number", "duplicate_key", "bad_json", "bad_schema", "unknown_key", "missing_field",
              "bad_type", "bad_id", "bad_rational", "empty_input", "count_cap", "grid_too_large", "duplicate_id",
              "unknown_caretaker", "bad_on_unmeasured", "bad_on_expiry", "duplicate_record", "domain_error",
              "bit_budget_exceeded"]

class DenySetTests(unittest.TestCase):
    def test_codes_in_code_equal_table(self):
        with open(os.path.join(H, "anchor.py"), encoding="utf-8") as fh: src = fh.read()
        codes = set(re.findall(r'Deny\("([a-z_0-9]+)"', src))
        self.assertEqual(codes, set(DENY_TABLE)); self.assertEqual(len(DENY_TABLE), len(set(DENY_TABLE)))

if __name__ == "__main__":
    unittest.main()
