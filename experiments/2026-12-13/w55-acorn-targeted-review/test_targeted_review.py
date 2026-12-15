"""w55 unit tests (stdlib unittest). Run: python3 -B test_targeted_review.py [--failfast]"""
import ast
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as F

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle  # noqa: E402
import targeted_review as T  # noqa: E402

FX = os.path.join(HERE, "fixtures")
EXP = json.load(open(os.path.join(FX, "EXPECTED.json"), encoding="utf-8"))


def run_file(sub, rel):
    o, e = io.StringIO(), io.StringIO()
    c = T.main([sub, os.path.join(FX, rel)], o, e)
    return c, o.getvalue(), e.getvalue()


def run_argv(argv):
    o, e = io.StringIO(), io.StringIO()
    c = T.main(argv, o, e)
    return c, o.getvalue(), e.getvalue()


def load_doc(rel):
    with open(os.path.join(FX, rel), encoding="utf-8") as fh:
        return json.load(fh)


def model(rel):
    d = load_doc(rel)
    return T.validate("rank" if d["schema"] == "w55-rank/1" else "simulate", d)


def lines(rel):
    return EXP[rel]["stdout"].splitlines()


def field(line, name):
    for tok in line.split():
        if tok.startswith(name + "="):
            return tok.split("=", 1)[1]
    raise KeyError(name)


class T1Fixtures(unittest.TestCase):
    def test_every_fixture_exact(self):
        self.assertGreaterEqual(len(EXP), 100)
        for rel, e in sorted(EXP.items()):
            self.assertEqual(run_file(e["sub"], rel), (e["exit"], e["stdout"], e["stderr"]), rel)

    def test_deny_shape_and_fixed_template(self):
        for rel, e in EXP.items():
            if e["exit"] != 2:
                continue
            self.assertEqual(e["stdout"], "", rel)
            self.assertEqual(e["stderr"].count("\n"), 1, rel)
            self.assertTrue(e["stderr"].endswith("\n"))
            code = e["stderr"][5:].split(":")[0]
            self.assertEqual(e["stderr"], "DENY %s: %s\n" % (code, T.DETAIL[code]), rel)
            e["stderr"].encode("ascii")
        for code, text in T.PRECEDENCE:
            self.assertTrue(text and text.isascii() and "\n" not in text, code)

    def test_echo_fixtures_never_echo(self):
        names = [r for r in EXP if r.startswith("echo/")]
        self.assertEqual(len(names), 12)
        for rel in names:
            code = rel[5:].split("-")[0]
            c, o, e = run_file("simulate", rel)
            self.assertEqual((c, o, e.encode("ascii")), (2, "", ("DENY %s: %s\n" % (code, T.DETAIL[code])).encode("ascii")), rel)
            self.assertNotIn("fake", e)

    def test_all_24_codes_reachable(self):
        seen = {e["stderr"][5:].split(":")[0] for e in EXP.values() if e["exit"] == 2}
        seen |= {"bad_argv", "io_error", "bit_budget_exceeded"}
        self.assertEqual(sorted(seen), sorted(c for c, _ in T.PRECEDENCE))
        self.assertEqual(len(T.PRECEDENCE), 24)

    def test_precedence_pairs(self):
        order = [c for c, _ in T.PRECEDENCE]
        pairs = sorted(r for r in EXP if r.startswith("pairs/"))
        self.assertGreaterEqual(len(pairs), 20)
        for rel in pairs:
            win, lose = rel[len("pairs/p00_"):-5].split("__over__")
            self.assertEqual(EXP[rel]["stderr"], "DENY %s: %s\n" % (win, T.DETAIL[win]), rel)
            if order.index(win) > order.index(lose):
                self.assertIn(win, ("bad_id", "bad_enum"), rel)
        self.assertEqual(run_argv(["nope", "missing.json"])[2], "DENY bad_argv: %s\n" % T.DETAIL["bad_argv"])
        self.assertEqual(run_argv(["simulate", "/dev/zero"])[2], "DENY io_error: %s\n" % T.DETAIL["io_error"])
        d = load_doc("deny/domain_error.json")
        saved = T.BIT_BUDGET
        T.BIT_BUDGET = 40
        try:
            with self.assertRaises(T.Deny) as cm:
                T.validate("simulate", d)
            self.assertEqual(cm.exception.code, "domain_error")
        finally:
            T.BIT_BUDGET = saved

    def test_pinned_scenarios(self):
        want = {
            "scenarios/scen_A_beats_baselines.json": ("ESCALATE rate_above_threshold", [
                ("ESCALATE", 2, "0.9256", "0.0446"), ("ESCALATE", 1, "0.9185", "0.0474"), ("HOLD", 5, "0.7435", "0.0286"),
                ("ESCALATE", 1, "0.9185", "0.0474"), ("HOLD", 5, "0.8607", "0.0290"), ("ESCALATE", 2, "0.9475", "0.0418")]),
            "scenarios/scen_B_boundary.json": ("ESCALATE rate_above_threshold", [
                ("ESCALATE", 5, "0.9350", "0.0278"), ("HOLD", 5, "0.7878", "0.0268"), ("ESCALATE", 5, "0.9137", "0.0292"),
                ("HOLD", 5, "0.6647", "0.0255"), ("HOLD", 5, "0.7646", "0.0264"), ("HOLD", 5, "0.8970", "0.0259")]),
            "scenarios/scen_C_ringcap1.json": ("ESCALATE rate_above_threshold", [
                ("ESCALATE", 2, "0.9256", "0.0446"), ("ESCALATE", 1, "0.9185", "0.0474"), ("HOLD", 3, "0.8029", "0.0362"),
                ("ESCALATE", 1, "0.9185", "0.0474"), ("HOLD", 3, "0.8029", "0.0362"), ("ESCALATE", 2, "0.9475", "0.0418")]),
        }
        for rel, (top, rows) in want.items():
            ls = lines(rel)
            self.assertEqual(ls[0], top)
            for line, (v, n, p, var) in zip(ls[1:], rows):
                self.assertEqual(field(line, "verdict"), v, line)
                self.assertEqual(int(field(line, "reviews")), n, line)
                self.assertEqual("%.4f" % F(field(line, "p_above")), p, line)
                self.assertEqual("%.4f" % F(field(line, "var")), var, line)
        self.assertEqual(field(lines("scenarios/scen_C_ringcap1.json")[3], "reason"), "ring_caps_or_pool_exhausted")
        ls = lines("scenarios/rank_A_target.json")
        self.assertEqual(ls[:2], ["HOLD undecided", "p_above=21522779897873/29197986184125"])
        self.assertEqual([x.split()[1] for x in ls[2:]], ["a00", "a05", "a06", "a08", "a01"])
        self.assertEqual(len({field(x, "target_gain") for x in ls[2:5]}), 1)

    def test_top_line_semantics(self):
        self.assertEqual(lines("scenarios/policies_disagree_witness.json")[0], "ESCALATE policies_disagree")
        ls = lines("scenarios/hold_top_A_budget1.json")
        self.assertEqual(ls[0], "HOLD budget_exhausted")
        self.assertTrue(any(field(x, "verdict") == "ESCALATE" for x in ls[2:]))
        self.assertEqual(lines("scenarios/scen_A_beats_baselines.json")[0], "ESCALATE rate_above_threshold")
        res = {p: ("HOLD", "budget_exhausted") for p in T.POLICIES}
        res["target_vr"] = ("HEALTHY", "rate_at_or_below_threshold")
        self.assertEqual(T.top_verdict(res), ("HEALTHY", "rate_at_or_below_threshold"))
        res["first_k"] = ("ESCALATE", "rate_above_threshold")
        self.assertEqual(T.top_verdict(res), ("ESCALATE", "policies_disagree"))

    def test_gate_boundaries_exact(self):
        self.assertEqual(lines("boundary/hi_eq_one_minus_alpha.json")[0], "ESCALATE rate_above_threshold")
        self.assertEqual(field(lines("boundary/hi_eq_one_minus_alpha.json")[1], "p_above"), "2/3")
        self.assertEqual(EXP["boundary/hi_eq_alpha.json"]["exit"], 0)
        self.assertEqual(field(lines("boundary/hi_eq_alpha.json")[1], "p_above"), "1/3")
        self.assertEqual(field(lines("boundary/grid_point_eq_tau.json")[1], "p_above"), "1/3")
        self.assertEqual(lines("boundary/grid_point_eq_tau.json")[0], "HEALTHY rate_at_or_below_threshold")
        self.assertFalse(float(F(2, 3)) >= 1 - float(F(1, 3)))
        self.assertTrue(F(2, 3) >= 1 - F(1, 3))

    def test_stop_on_decision_false_end_state(self):
        ls = lines("stop/decided_from_start.json")
        self.assertEqual([int(field(x, "reviews")) for x in ls[1:]], [0, 2, 5, 5, 5, 5])
        a = lines("stop/revert_true.json")
        b = lines("stop/revert_to_hold_false.json")
        self.assertNotEqual(field(a[1], "verdict"), "HOLD")
        self.assertEqual(field(b[1], "verdict"), "HOLD")
        self.assertEqual(b[0].split()[0], "HOLD")

    def test_ring_cap_pre_reviewed(self):
        for rel in ("ringcap/pre_reviewed_cap_minus_1.json", "ringcap/pre_reviewed_at_cap.json"):
            self.assertEqual([int(field(x, "reviews")) for x in lines(rel)[1:]], [3] * 6, rel)
        ls = lines("ringcap/rank_pre_reviewed_at_cap_first_k.json")
        self.assertEqual([x.split()[1] for x in ls[2:]], ["a03", "a04", "a05"])
        self.assertEqual(len(lines("ringcap/rank_pre_reviewed_at_cap_target.json")), 5)

    def test_mirror_tie_lowest_index(self):
        for rel in ("ringcap/mirror_tie_high_bin_first.json", "ringcap/mirror_tie_low_bin_first.json"):
            m = model(rel)
            post = T.posterior(m, {})
            g0, g1 = T.target_vr(m, post, 0), T.target_vr(m, post, 1)
            self.assertEqual(g0, g1)
            self.assertNotEqual(m["items"][0]["b"], m["items"][1]["b"])
            self.assertEqual([x.split()[1] for x in lines(rel)[2:]], ["a00", "a01"])

    def test_random_lcg_first_key(self):
        want = {0: [0, 4, 2, 5, 1, 3], 7: [5, 1, 2, 0, 3, 4], 2**31 - 1: [1, 4, 2, 0, 3, 5]}
        for seed, order in want.items():
            k = T.lcg_keys(seed, 6)
            self.assertEqual(sorted(range(6), key=lambda i: (k[i], i)), order, seed)
            self.assertEqual(k[0], (1103515245 * seed + 12345) % 2**31)
            ls = lines("lcg/rank_seed_%d.json" % seed)
            self.assertEqual([int(x.split()[1][1:]) for x in ls[2:]], order[:5])

    def test_rank_field_names_and_grammar(self):
        rat = "(0|-?[1-9][0-9]*)(/[1-9][0-9]*)?"
        import re
        rx = re.compile(rat, re.ASCII)
        for rel, e in EXP.items():
            for line in e["stdout"].splitlines():
                self.assertNotIn("gain=-", line)
                for tok in line.split():
                    if "=" in tok:
                        k, v = tok.split("=", 1)
                        if k in ("p_above", "mean", "var", "target_gain", "theta_gain", "distance_to_half", "lcg_key", "position"):
                            self.assertTrue(rx.fullmatch(v), (rel, tok))
                            self.assertFalse(v.startswith("-"), (rel, tok))
                            fr = F(v)
                            self.assertEqual(v, str(fr.numerator) if fr.denominator == 1 else "%d/%d" % (fr.numerator, fr.denominator))
        self.assertEqual(lines("boundary/rank_p_above_one.json")[1], "p_above=1")
        self.assertEqual(lines("boundary/rank_p_above_zero.json")[1], "p_above=0")
        self.assertIn("target_gain=0", lines("boundary/rank_p_above_one.json")[2].split())
        self.assertIn("distance_to_half=", lines("scenarios/rank_A_uncertain.json")[2])
        self.assertIn("score_bin=s4", lines("scenarios/rank_A_max_score.json")[2])
        self.assertIn("position=0", lines("scenarios/rank_A_first_k.json")[2])


class T2Arithmetic(unittest.TestCase):
    def docs(self):
        out = []
        for rel, e in sorted(EXP.items()):
            if e["exit"] != 2 and "worst" not in rel:
                out.append(model(rel))
        return out

    def test_invariants_corrected(self):
        m = model("gain/flat_bin_target_196_3025.json")
        post = T.posterior(m, {})
        self.assertEqual([T.target_vr(m, post, i) for i in range(3)], [F(196, 3025)] * 3)
        self.assertEqual([T.theta_vr(m, post, i) for i in range(3)], [F(1, 25)] * 3)
        for m in self.docs():
            post = T.posterior(m, T.initial_reviewed(m))
            self.assertEqual(sum(post), 1)
            self.assertTrue(all(p >= 0 for p in post))
            v = T.gate(m, post)[0]
            n = len(m["items"])
            tg = [T.target_vr(m, post, i) for i in range(n)]
            th = [T.theta_vr(m, post, i) for i in range(n)]
            self.assertTrue(all(g >= 0 for g in tg + th))
            for i in range(n):
                for j in range(n):
                    if m["items"][i]["b"] == m["items"][j]["b"]:
                        self.assertEqual(tg[i], tg[j])
            if v == "HOLD":
                self.assertTrue(all(g > 0 for g in tg + th))
            mean, var = T.variance(m, post)
            for i in range(n):
                q = T.q_list(m, i)
                p1 = sum(p * x for p, x in zip(post, q))
                if 0 < p1 < 1:
                    pp = [p * x / p1 for p, x in zip(post, q)]
                    pa = [p * (1 - x) / (1 - p1) for p, x in zip(post, q)]
                    v1 = sum(p * g * g for p, g in zip(pp, m["grid"])) - sum(p * g for p, g in zip(pp, m["grid"])) ** 2
                    v0 = sum(p * g * g for p, g in zip(pa, m["grid"])) - sum(p * g for p, g in zip(pa, m["grid"])) ** 2
                    self.assertEqual(th[i], var - (p1 * v1 + (1 - p1) * v0))
                    h = sum(p for p, g in zip(post, m["grid"]) if g > m["thr"])
                    h1 = sum(p for p, g in zip(pp, m["grid"]) if g > m["thr"])
                    h0 = sum(p for p, g in zip(pa, m["grid"]) if g > m["thr"])
                    self.assertEqual(tg[i], h * (1 - h) - (p1 * h1 * (1 - h1) + (1 - p1) * h0 * (1 - h0)))

    def test_mass_positive_every_reachable_state(self):
        rng = random.Random(11)
        for m in self.docs():
            n = len(m["items"])
            for _ in range(4):
                st = dict(T.initial_reviewed(m))
                for i in range(n):
                    if i not in st and rng.random() < 0.5:
                        st[i] = m["items"][i]["truth"] or rng.choice(["present", "absent"])
                w = []
                for g, p in zip(m["grid"], m["prior"]):
                    x = p
                    for i, it in enumerate(m["items"]):
                        _, l1, l0 = m["bins"][it["b"]]
                        x *= T.factor(g, l1, l0, st.get(i, "none"))
                    w.append(x)
                self.assertGreater(sum(w), 0)

    def test_caps_and_determinism(self):
        for m in self.docs():
            if m["policy"] is not None:
                continue
            for p in T.POLICIES:
                r = T.simulate_policy(m, p)
                self.assertLessEqual(r[2], m["budget"])
                self.assertEqual(r, T.simulate_policy(m, p))

    def test_gate_monotone_in_alpha(self):
        m = model("scenarios/scen_B_boundary.json")
        post = T.posterior(m, {})
        for a in (F(1, 10), F(1, 5), F(3, 10), F(2, 5), F(49, 100)):
            hi = T.p_above(m, post)
            mm = dict(m, alpha=a)
            v = T.gate(mm, post)[0]
            mm2 = dict(m, alpha=min(a + F(1, 100), F(49, 100)))
            if v != "HOLD":
                self.assertNotEqual(T.gate(mm2, post)[0], "HOLD", hi)

    def test_bit_budget_lowered_and_worst(self):
        saved = T.BIT_BUDGET
        T.BIT_BUDGET = 40
        try:
            c, o, e = run_file("simulate", "scenarios/scen_A_beats_baselines.json")
        finally:
            T.BIT_BUDGET = saved
        self.assertEqual((c, o, e), (2, "", "DENY bit_budget_exceeded: %s\n" % T.DETAIL["bit_budget_exceeded"]))
        T.STATS["max_bits"] = 0
        c, o, e = run_file("simulate", "scenarios/worst_2505_bits.json")
        self.assertEqual(c, 1)
        self.assertGreater(T.STATS["max_bits"], 2000)
        self.assertLessEqual(T.STATS["max_bits"], T.BIT_BUDGET)
        self.assertEqual(T.BIT_BUDGET, 8192)

    def test_no_float_in_engine(self):
        tree = ast.parse(open(os.path.join(HERE, "targeted_review.py"), encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, ("float", "int"))
            if isinstance(node, ast.Constant):
                self.assertNotIsInstance(node.value, float)


class T3Hardening(unittest.TestCase):
    def cli(self, *args, timeout=5):
        return subprocess.run([sys.executable, "-B", os.path.join(HERE, "targeted_review.py")] + list(args),
                              capture_output=True, timeout=timeout, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))

    def test_io_error_non_regular(self):
        want = ("DENY io_error: %s\n" % T.DETAIL["io_error"]).encode()
        with tempfile.TemporaryDirectory() as td:
            fifo = os.path.join(td, "fifo")
            os.mkfifo(fifo)
            link = os.path.join(td, "zero_link")
            os.symlink("/dev/zero", link)
            for path in (fifo, td, "/dev/zero", link, os.path.join(td, "missing.json")):
                r = self.cli("simulate", path)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, b"", want), path)

    def test_bad_argv(self):
        want = ("DENY bad_argv: %s\n" % T.DETAIL["bad_argv"]).encode()
        for args in ([], ["rank"], ["nope", "x"], ["simulate", "a", "b"]):
            r = self.cli(*args)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, b"", want), args)

    def test_exit_codes_and_determinism(self):
        a = self.cli("simulate", os.path.join(FX, "scenarios/scen_A_beats_baselines.json"))
        b = self.cli("simulate", os.path.join(FX, "scenarios/scen_A_beats_baselines.json"))
        self.assertEqual((a.returncode, a.stdout, a.stderr), (b.returncode, b.stdout, b"" if False else b.stderr))
        self.assertEqual(a.returncode, 1)
        self.assertEqual(self.cli("simulate", os.path.join(FX, "boundary/hi_eq_alpha.json")).returncode, 0)
        r = self.cli("simulate", os.path.join(FX, "echo/duplicate_key-newline.json"))
        self.assertEqual((r.returncode, r.stdout, r.stderr.count(b"\n")), (2, b"", 1))

    def test_dos_inputs_complete(self):
        for rel in ("deny/too_deep-65536_brackets.json", "deny/too_deep-13k_objects.json", "deny/bad_json-escaped_quotes.json",
                    "deny/count_cap-seed_4300_digits.json", "deny/bad_json-seed_5000_digits.json", "deny/input_too_large.json",
                    "scenarios/worst_2505_bits.json"):
            r = self.cli("simulate", os.path.join(FX, rel), timeout=20)
            self.assertEqual(r.returncode, EXP[rel]["exit"], rel)

    def test_size_boundary(self):
        base = json.dumps(load_doc("scenarios/scen_A_beats_baselines.json")).encode()
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "x.json")
            for size, code in ((65536, 1), (65537, 2)):
                with open(p, "wb") as fh:
                    fh.write(base + b" " * (size - len(base)))
                self.assertEqual(run_argv(["simulate", p])[0], code, size)


def _texts():
    out = []
    for root, dirs, files in os.walk(HERE):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            out.append((os.path.relpath(p, HERE), open(p, "rb").read()))
    day = os.path.join(os.path.dirname(HERE), "README.md")
    if os.path.exists(day):
        row = [ln for ln in open(day, "rb").read().split(b"\n") if b"w55-acorn-targeted-review" in ln]
        out.append(("day-row-4", b"\n".join(row)))
    return out


STEMS_HEX = ["70617373", "616c6c6f77", "766f74", "656e73656d626c", "6167677265676174", "6d616a6f72697479", "6a757279",
             "6d756c74692d6a75646765", "6b656570", "617070726f7665", "7065726d6974", "636865636b6572", "706970", "6c6564676572",
             "7369676e6564", "70616964", "2f746d70", "2f686f6d65", "2f776f726b7370616365", "706970656661696c",
             "6c6f67696e2d6761746564", "636c6f75646167656e74", "736d697468", "637572736f725f6167656e74", "3c646976", "3c212d2d",
             "3c3c3c3c3c3c3c", "3e3e3e3e3e3e3e", "6769746875622e636f6d2f636f65766f6c7574696f6e2d6c6162"]


class T4Docs(unittest.TestCase):
    def stems(self):
        out = []
        for h in STEMS_HEX:
            out.append(bytes.fromhex(h))
        return out

    def test_banned_stems_zero(self):
        stems = self.stems()
        texts = _texts()
        self.assertTrue(any(n == "day-row-4" for n, _ in texts) or not os.path.exists(os.path.join(os.path.dirname(HERE), "README.md")))
        for name, data in texts:
            low = data.lower() + b"\n" + name.lower().encode()
            for s in stems:
                self.assertNotIn(s, low, (name, s))

    def test_eig_only_as_surrogate_or_citation(self):
        word = "E" + "IG"
        ok = (word + " surrogate", "Target " + word)
        for name, data in _texts():
            t = data.decode("utf-8", errors="replace")
            for ctx in ok:
                t = t.replace(ctx, "")
            self.assertNotIn(word, t, name)

    def test_readme_precedence_equals_code(self):
        rd = open(os.path.join(HERE, "README.md"), encoding="utf-8").read()
        sec = rd.split("## DENY precedence", 1)[1].split("\n## ", 1)[0]
        rows = [r for r in sec.splitlines() if r.startswith("| ") and r[2:3].isdigit()]
        got = [(r.split("|")[2].strip().strip(chr(96)), r.split("|")[3].strip()) for r in rows]
        self.assertEqual(got, T.PRECEDENCE)
        self.assertEqual([r.split("|")[1].strip() for r in rows], [str(i) for i in range(1, 25)])

    def test_readme_required_statements(self):
        rd = open(os.path.join(HERE, "README.md"), encoding="utf-8").read()
        for s in ("2609.25657", "CC BY 4.0", "MIT", "github.com/timmh/acorn", "citation_title", "zero copied code",
                  "quadratic targeted gain (EIG surrogate)", "2,505 bits", "3.27x", "items <= 24", "lcm <= 100", "HOLD"):
            self.assertIn(s, rd)
        self.assertNotIn("no_informative_item", rd + open(os.path.join(HERE, "targeted_review.py")).read())


def gen_doc(rng, k):
    dens = [2, 4, 5, 10, 20]
    D = rng.choice(dens)
    h = rng.randint(2, min(8, D + 1))
    pts = sorted(rng.sample(range(0, D + 1), h))
    if not any(0 < p < D for p in pts):
        pts = sorted(set(pts[:-1] + [D // 2]))
    grid = [str(F(p, D)) for p in pts]
    w = [rng.randint(1, 5) for _ in grid]
    prior = [str(F(x, sum(w))) for x in w]
    while True:
        nb = rng.randint(2, 4)
        a = [rng.randint(1, 6) for _ in range(nb)]
        b = [rng.randint(1, 6) for _ in range(nb)]
        pr = sorted(zip(a, b), key=lambda t: F(t[0] * sum(b), t[1] * sum(a)))
        rat = [F(x * sum(b), y * sum(a)) for x, y in pr]
        if len(set(rat)) == nb:
            break
    bins = [{"id": "s%d" % i, "l1": str(F(x, sum(a))), "l0": str(F(y, sum(b)))} for i, (x, y) in enumerate(pr)]
    n = rng.randint(2, 9)
    items = []
    for i in range(n):
        tr = rng.choice(["present", "absent"])
        rv = tr if rng.random() < 0.15 else "none"
        items.append({"id": "a%02d" % i, "ring": "r%d" % rng.randint(1, 3), "bin": rng.choice(bins)["id"], "review": rv, "truth": tr})
    thr = rng.choice(["1/4", "3/10", "1/2", "7/10"])
    doc = {"schema": "w55-simulate/1", "grid": grid, "prior": prior, "bins": bins, "items": items, "threshold": thr,
           "alpha": rng.choice(["1/10", "1/5", "1/3"]), "budget": rng.randint(1, 5), "ring_cap": rng.randint(1, 3),
           "seed": rng.randint(0, 2**31 - 1), "stop_on_decision": rng.random() < 0.5, "on_unmeasured": "HOLD"}
    rk = {kk: v for kk, v in doc.items() if kk != "stop_on_decision"}
    rk["schema"] = "w55-rank/1"
    rk["policy"] = T.POLICIES[k % 6]
    rk["items"] = [{kk: v for kk, v in it.items() if kk != "truth"} for it in items]
    return doc, {kk: rk[kk] for kk in T.TOP["rank"]}


class T5Oracle(unittest.TestCase):
    def same(self, text, sub):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "d.json")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(text)
            c, o, e = run_argv([sub, p])
        self.assertEqual(e, "")
        self.assertEqual(o.splitlines(), oracle.lines_for(text))

    def test_oracle_fixtures_and_naru_sweep(self):
        n = 0
        for rel, e in sorted(EXP.items()):
            if e["exit"] != 2:
                with open(os.path.join(FX, rel), encoding="utf-8") as fh:
                    self.assertEqual(e["stdout"].splitlines(), oracle.lines_for(fh.read()), rel)
                n += 1
        for rel in ("scenarios/scen_A_beats_baselines.json", "scenarios/scen_B_boundary.json"):
            base = load_doc(rel)
            for stop in (True, False):
                for budget in range(1, 6):
                    for cap in range(1, 4):
                        d = dict(base, budget=budget, ring_cap=cap, stop_on_decision=stop)
                        self.same(json.dumps(d), "simulate")
                        n += 1
        self.assertGreaterEqual(n, 90)

    def test_oracle_300_seeded_cohorts(self):
        rng = random.Random(2026121355)
        for k in range(300):
            doc, rk = gen_doc(rng, k)
            self.same(json.dumps(doc), "simulate")
            self.same(json.dumps(rk), "rank")


def main():
    failfast = "--failfast" in sys.argv
    suite = unittest.TestSuite()
    for cls in (T1Fixtures, T2Arithmetic, T3Hardening, T4Docs, T5Oracle):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, verbosity=0, failfast=failfast)
    names = []
    res = runner._makeResult()
    res.failfast = failfast
    for t in suite:
        if res.shouldStop:
            break
        before = len(res.failures) + len(res.errors)
        t(res)
        tag = "ok" if len(res.failures) + len(res.errors) == before else "FAIL"
        names.append("%s %s.%s" % (tag, type(t).__name__, t._testMethodName))
    for n in names:
        print(n)
    for t, tb in res.failures + res.errors:
        sys.stderr.write(tb[-1500:])
    print("summary tests=%d failures=%d errors=%d" % (res.testsRun, len(res.failures), len(res.errors)))
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
