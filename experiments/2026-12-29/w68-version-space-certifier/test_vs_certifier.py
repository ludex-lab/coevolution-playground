import hashlib
import inspect
import io
import itertools
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import vs_certifier as m

FIX = ("xor", (0, 1))  # fixture-only rule; the scored family is not sampled here
SCRIPT = os.path.join(HERE, "vs_certifier.py")


def labelled(rule, xs):
    return [(x, m.truth(rule, x)) for x in xs]


def cli(*args):
    p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class CertifierTests(unittest.TestCase):
    def test_disagreeing_version_space_holds(self):
        demos = [((1, 0, 0, 0), 1)]
        target = (0, 1, 1, 0)
        vs = m.version_space(demos)
        self.assertGreater(len(vs), 1)
        self.assertEqual({m.run_prog(p, target) for p in vs}, {0, 1})
        self.assertEqual(m.oracle(demos, target)[0], "HOLD")

    def test_agreeing_version_space_certifies(self):
        rule = ("prog", ("lit", (2, 1)))
        xs = [(1, 0, 1, 0), (0, 1, 1, 1), (1, 1, 0, 0), (0, 0, 0, 1)]
        demos = labelled(rule, xs)
        target = (0, 0, 1, 0)
        self.assertNotIn(target, xs)
        vs = m.version_space(demos)
        self.assertGreaterEqual(len(vs), 1)
        self.assertEqual({m.run_prog(p, target) for p in vs}, {1})
        self.assertEqual(m.oracle(demos, target)[:2], ("CERTIFIED", 1))

    def test_outside_rule_can_be_certified_wrong(self):
        xs = [(1, 0, 0, 0), (0, 0, 0, 0), (1, 1, 0, 0)]
        target = (0, 1, 0, 0)
        demos = labelled(FIX, xs)
        table = [m.truth(FIX, x) for x in m.CTX]
        self.assertTrue(all([m.run_prog(p, x) for x in m.CTX] != table for p in m.G))
        self.assertEqual(len(m.version_space(demos)), 1)
        v, pred, _ = m.oracle(demos, target)
        self.assertEqual(v, "CERTIFIED")
        self.assertNotEqual(pred, m.truth(FIX, target))

    def test_empty_version_space_holds(self):
        xs = [(0, 0, 0, 0), (1, 0, 0, 0), (0, 1, 0, 0), (1, 1, 0, 0)]
        demos = labelled(FIX, xs)
        self.assertEqual(len(set(xs)), 4)
        vs = m.version_space(demos)
        self.assertEqual(vs, [])
        self.assertEqual(m.oracle(demos, (1, 1, 1, 1)), ("HOLD", None, 0))

    def test_grammar_has_34_distinct_tables(self):
        tables = {tuple(m.run_prog(p, x) for x in m.CTX) for p in m.G}
        self.assertEqual(len(m.G), 34)
        self.assertEqual(len(tables), 34)

    def test_oracle_reads_neither_true_rule_nor_regime(self):
        self.assertEqual(list(inspect.signature(m.oracle).parameters), ["demos", "target"])
        names = set(m.oracle.__code__.co_names) | set(m.version_space.__code__.co_names)
        self.assertEqual(names & {"truth", "rule", "regime", "draw_rule", "rule_in", "rule_out"}, set())
        xs = [(1, 0, 0, 0), (0, 0, 0, 0), (1, 1, 0, 0)]
        demos = labelled(FIX, xs)
        target = (0, 1, 0, 0)
        before = m.oracle(demos, target)
        self.assertEqual(before[0], "CERTIFIED")
        self.assertNotEqual(before[1], m.truth(FIX, target))
        self.assertEqual(m.oracle(demos, target), before)
        # If the oracle consulted a stored true rule or regime, these would change its answer.
        had_rule = hasattr(m, "TRUE_RULE")
        had_regime = hasattr(m, "REGIME")
        try:
            m.TRUE_RULE = FIX
            self.assertEqual(m.oracle(demos, target), before)
            del m.TRUE_RULE
            m.REGIME = "out"
            self.assertEqual(m.oracle(demos, target), before)
            agree = labelled(("prog", ("lit", (2, 1))), [(1, 0, 1, 0), (0, 1, 1, 1), (1, 1, 0, 0), (0, 0, 0, 1)])
            plain = m.oracle(agree, (0, 0, 1, 0))
            self.assertEqual(plain[0], "CERTIFIED")
            self.assertEqual(m.oracle(agree, (0, 0, 1, 0)), plain)
        finally:
            if not had_rule and hasattr(m, "TRUE_RULE"):
                del m.TRUE_RULE
            if not had_regime and hasattr(m, "REGIME"):
                del m.REGIME

    def test_run_output_ignores_hidden_rule_and_regime(self):
        real_draw = m.draw_rule
        try:
            m.draw_rule = lambda rng, regime: FIX
            one = m.run(5, 30, 4, "in")["all"]
            two = m.run(5, 30, 4, "out")["all"]
        finally:
            m.draw_rule = real_draw
        rng = random.Random(5)
        cert = wrong = 0
        for _ in range(30):
            xs = rng.sample(m.CTX, 4)
            demos = labelled(FIX, xs)
            survivors = [p for p in m.G if all(m.run_prog(p, x) == y for x, y in demos)]
            for t in m.CTX:
                if t in xs or not survivors:
                    continue
                outs = {m.run_prog(p, t) for p in survivors}
                if len(outs) == 1:
                    cert += 1
                    wrong += int(outs.pop() != m.truth(FIX, t))
        self.assertGreater(wrong, 0)
        self.assertEqual((one["cert"], one["cert_wrong"]), (cert, wrong))
        self.assertEqual(one, two)

    def test_in_grammar_run_matches_reference_counts(self):
        g = m.run(68001, 300, 4, "in")["all"]
        self.assertEqual(g["targets"], 3600)
        self.assertEqual(g["cert"], 1304)
        self.assertEqual(g["cert_wrong"], 0)
        self.assertEqual(g["hold"], 2296)
        self.assertEqual(g["empty_vs"], 0)
        self.assertEqual(g["split"], 2296)
        self.assertEqual(g["hold"], g["empty_vs"] + g["split"])
        self.assertEqual(g, m.run(68001, 300, 4, "in")["all"])

    def test_targets_exclude_demonstration_contexts(self):
        for k in (1, 4, 8):
            g = m.run(68001, 30, k, "in")["all"]
            self.assertEqual(g["targets"], 30 * (16 - k))

    def test_forced_null_and_h2_use_disagreement_denominator(self):
        g = m.run(68001, 300, 4, "in")["all"]
        self.assertGreater(g["split"], 0)
        self.assertGreater(g["cert"], 0)
        # independent recomputation on regime in
        rng = random.Random(68001)
        exp = Fraction(0)
        split = 0
        for _ in range(300):
            rule = m.rule_in(rng)
            xs = rng.sample(m.CTX, 4)
            demos = labelled(rule, xs)
            vs = m.version_space(demos)
            for t in m.CTX:
                if t in xs:
                    continue
                v, pred, nvs = m.oracle(demos, t)
                if v == "HOLD" and nvs:
                    split += 1
                    exp += Fraction(sum(1 for p in vs if m.run_prog(p, t) != m.truth(rule, t)), len(vs))
        self.assertEqual(split, g["split"])
        self.assertEqual(exp, g["split_exp_wrong"])
        res = m.build_results(68001, 300, 4, "in")
        o = res["overall"]
        self.assertEqual(o["forced_null_expected_wrong_share_on_disagreement"], m.fs(exp / split))
        h2 = exp / split - Fraction(g["cert_wrong"], g["cert"])
        self.assertEqual(o["h2_gap"], m.fs(h2))

    def test_wrong_count_uses_true_label(self):
        g = m.run(68001, 300, 4, "in")["all"]
        self.assertGreater(g["cert"], 0)
        self.assertEqual(g["cert_wrong"], 0)
        self.assertEqual(g["cert_correct"], g["cert"])

    def test_baselines_tie_rules(self):
        demos = [((1, 1, 0, 1), 0), ((1, 1, 1, 0), 1), ((0, 0, 0, 0), 1), ((0, 0, 1, 1), 0)]
        target = (1, 1, 0, 0)
        # precondition: two nearest demonstrations at distance 1 with different labels
        d = sorted(m.hamming(x, target) for x, _ in demos)
        self.assertEqual(d[0], 1)
        self.assertEqual(d[1], 1)
        self.assertEqual(d[2], 2)
        near = [lab for x, lab in demos if m.hamming(x, target) == 1]
        self.assertEqual(sorted(near), [0, 1])
        self.assertEqual(m.nearest_copy_accuracy(demos, target, 1), Fraction(1, 2))
        # precondition: labels split 2:2
        self.assertEqual(sum(lab for _, lab in demos), 2)
        self.assertEqual(m.frequent_label_accuracy(demos, 0), Fraction(1, 2))
        self.assertEqual(m.frequent_label_accuracy(demos, 1), Fraction(1, 2))
        three = demos[:3]
        self.assertEqual(sum(lab for _, lab in three), 2)
        self.assertEqual(m.frequent_label_accuracy(three, 1), Fraction(1))
        self.assertEqual(m.frequent_label_accuracy(three, 0), Fraction(0))
        one = [((0, 0, 0, 1), 0)]
        self.assertEqual(m.nearest_copy_accuracy(one, target, 0), Fraction(1))

    def test_baselines_reported_on_certified_targets(self):
        res = m.build_results(68001, 300, 4, "in")
        o = res["overall"]
        self.assertNotEqual(o["baseline_nearest_demonstration_copy_accuracy_on_certified"], "n/a")
        self.assertNotEqual(o["baseline_most_frequent_demonstration_label_accuracy_on_certified"], "n/a")
        for key in ("baseline_nearest_demonstration_copy_accuracy_on_certified",
                    "baseline_most_frequent_demonstration_label_accuracy_on_certified"):
            f = Fraction(o[key])
            self.assertLessEqual(f, 1)
            self.assertGreaterEqual(f, 0)
        self.assertEqual(res["polarity"]["base"], "n/a")
        self.assertEqual(res["polarity"]["negated"], "n/a")
        text = m.demo_text(res)
        self.assertIn("baseline nearest demonstration copy", text)
        self.assertIn("most frequent demonstration label", text)
        self.assertIn("polarity base: n/a", text)

    def test_empty_groups_report_na(self):
        g = m.new_group()
        rep = m.group_report(g)
        self.assertEqual(rep["correct_share_among_certified"], "n/a")
        self.assertEqual(rep["h2_gap"], "n/a")
        self.assertEqual(rep["baseline_nearest_demonstration_copy_accuracy_on_certified"], "n/a")
        self.assertEqual(m.verdicts(g)[3:], ("INCONCLUSIVE", "INCONCLUSIVE"))
        res = m.build_results(68001, 30, 4, "in")
        json.loads(m.results_text(res))
        m.demo_text(res)

    def test_polarity_labels(self):
        self.assertEqual(m.polarity_of(("or_of_ands", (((0, 1), (1, 1), (2, 1), (3, 1)), 0))), "base")
        self.assertEqual(m.polarity_of(("or_of_ands", (((0, 1), (1, 1), (2, 1), (3, 1)), 1))), "negated")
        self.assertIsNone(m.polarity_of(("prog", ("const", 1))))


class OutBranchFixtureTests(unittest.TestCase):
    """Checks which generator the out branch calls, and truth tables only. No demonstration draws."""

    def test_out_branch_calls_out_generator(self):
        calls = []
        real_out, real_in = m.rule_out, m.rule_in

        def spy_out(rng):
            calls.append("out")
            return FIX

        def spy_in(rng):
            calls.append("in")
            return ("prog", ("const", 0))

        m.rule_out, m.rule_in = spy_out, spy_in
        try:
            r_out = m.draw_rule(random.Random(1), "out")
            after_out = list(calls)
            r_in = m.draw_rule(random.Random(1), "in")
        finally:
            m.rule_out, m.rule_in = real_out, real_in
        self.assertEqual(after_out, ["out"])
        self.assertEqual(calls, ["out", "in"])
        self.assertEqual(r_out, FIX)
        self.assertEqual(r_in[0], "prog")

    def test_out_generator_truth_tables_outside_grammar(self):
        grammar_tables = {tuple(m.run_prog(p, x) for x in m.CTX) for p in m.G}
        self.assertEqual(len(grammar_tables), 34)
        seen = set()
        for perm in itertools.permutations(range(4)):
            for signs in itertools.product((0, 1), repeat=4):
                for flip in (0, 1):
                    rng = ScriptedRng(list(perm), list(signs) + [flip])
                    rule = m.rule_out(rng)
                    self.assertEqual(rule[0], "or_of_ands")
                    table = tuple(m.truth(rule, x) for x in m.CTX)
                    self.assertNotIn(table, grammar_tables)
                    seen.add(table)
        self.assertGreater(len(seen), 0)


class ScriptedRng:
    def __init__(self, perm, bits):
        self.perm = perm
        self.bits = list(bits)

    def sample(self, population, k):
        return list(self.perm)

    def randrange(self, n):
        return self.bits.pop(0)

    def choice(self, seq):
        return seq[0]


class CliTests(unittest.TestCase):
    def assertDenied(self, *args):
        code, out, err = cli(*args)
        self.assertEqual(code, 2, args)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("DENY"), err)

    def test_malformed_inputs_denied(self):
        base = ["--regime", "in"]
        for bad in (["--seed", "0"], ["--seed", "01"], ["--seed", "+5"], ["--seed", "2147483648"],
                    ["--seed", "\u0661"], ["--seed", "1_0"], ["--seed", ""],
                    ["--tasks", "29"], ["--tasks", "903"], ["--tasks", "31"], ["--tasks", "030"],
                    ["--k", "0"], ["--k", "9"], ["--k", "-1"],
                    ["--regime", "other"], ["--oracle", "maybe"],
                    ["--seed"], ["--unknown", "1"], ["seed", "3"],
                    ["--seed", "5", "--seed", "6"]):
            self.assertDenied(*(base + bad))
        self.assertDenied("--regime", "in", "--tasks", "9١")

    def test_unmeasured_holds(self):
        code, out, err = cli("--oracle", "unmeasured", "--regime", "in")
        self.assertEqual(code, 1)
        self.assertEqual(out, "HOLD\n")

    def test_measured_in_stdout_deterministic(self):
        a = cli("--seed", "68001", "--tasks", "30", "--k", "4", "--regime", "in")
        b = cli("--seed", "68001", "--tasks", "30", "--k", "4", "--regime", "in")
        self.assertEqual(a[0], 0)
        self.assertEqual(a[1], b[1])
        self.assertIn("H1", a[1])
        self.assertNotIn(".", a[1])

    def test_out_folder_rules(self):
        with tempfile.TemporaryDirectory() as td:
            fresh = os.path.join(td, "fresh")
            code, out, err = cli("--seed", "68001", "--tasks", "30", "--regime", "in", "--out", fresh)
            self.assertEqual(code, 0, err)
            self.assertTrue(os.path.isfile(os.path.join(fresh, "demo.out")))
            self.assertEqual(open(os.path.join(fresh, "demo.out")).read(), out)
            json.load(open(os.path.join(fresh, "results.json")))
            # non-empty now
            self.assertDenied("--seed", "68001", "--tasks", "30", "--regime", "in", "--out", fresh)
            empty = os.path.join(td, "empty")
            os.mkdir(empty)
            code, _, err = cli("--seed", "68001", "--tasks", "30", "--regime", "in", "--out", empty)
            self.assertEqual(code, 0, err)
            afile = os.path.join(td, "afile")
            open(afile, "w").close()
            self.assertDenied("--regime", "in", "--out", afile)
            link = os.path.join(td, "link")
            os.symlink(os.path.join(td, "nowhere"), link)
            self.assertDenied("--regime", "in", "--out", link)
            real = os.path.join(td, "real")
            os.mkdir(real)
            plink = os.path.join(td, "plink")
            os.symlink(real, plink)
            self.assertDenied("--regime", "in", "--out", os.path.join(plink, "child"))
            self.assertDenied("--regime", "in", "--out", HERE)
            self.assertDenied("--regime", "in", "--out", os.path.join(HERE, "sub"))
            self.assertDenied("--regime", "in", "--out", os.path.dirname(HERE))
            self.assertDenied("--regime", "in", "--out", os.path.join(td, "missing_parent", "x"))


class CheckScriptTests(unittest.TestCase):
    def run_check(self, folder):
        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(folder, "commit_order_check.py")],
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def copy_folder(self, td):
        dst = os.path.join(td, "exp")
        shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        return dst

    def strip_results(self, dst):
        for name in m.RESULT_FILES:
            p = os.path.join(dst, name)
            if os.path.lexists(p):
                os.remove(p)

    def write_fixture(self, dst):
        res = m.build_results(68001, 30, 4, "in")
        with open(os.path.join(dst, "results.json"), "w") as f:
            f.write(m.results_text(res))
        with open(os.path.join(dst, "demo.out"), "w") as f:
            f.write(m.demo_text(res))
        with open(os.path.join(dst, "README.md"), "w") as f:
            f.write("fixture\n")
        self.write_sums(dst)

    def write_sums(self, dst):
        names = sorted(n for n in os.listdir(dst) if n != "SHA256SUMS" and os.path.isfile(os.path.join(dst, n)))
        with open(os.path.join(dst, "SHA256SUMS"), "w") as f:
            for n in names:
                h = hashlib.sha256(open(os.path.join(dst, n), "rb").read()).hexdigest()
                f.write(f"{h}  {n}\n")

    def test_prereg_pin_matches(self):
        import commit_order_check as c
        data = open(os.path.join(HERE, "PREREG.md"), "rb").read()
        self.assertEqual(hashlib.sha256(data).hexdigest(), c.PREREG_SHA256)
        seed = m.locked_seed(data)
        self.assertTrue(1 <= seed <= 2147483647)
        self.assertNotEqual(seed, 68001)

    def test_commit1_state_exits_3(self):
        with tempfile.TemporaryDirectory() as td:
            dst = self.copy_folder(td)
            self.strip_results(dst)
            code, text = self.run_check(dst)
            self.assertEqual(code, 3, text)

    def test_in_fixture_result_edit_is_caught_after_checksum_refresh(self):
        import commit_order_check as c
        with tempfile.TemporaryDirectory() as td:
            dst = self.copy_folder(td)
            self.strip_results(dst)
            self.write_fixture(dst)
            ok, why = c.verify_against_rerun(dst, 68001, 30, 4, "in")
            self.assertTrue(ok, why)
            path = os.path.join(dst, "results.json")
            data = json.load(open(path))
            self.assertIn("certified", data["overall"])
            data["overall"]["certified"] = data["overall"]["certified"] + 1
            with open(path, "w") as f:
                f.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
            self.write_sums(dst)
            ok, why = c.verify_against_rerun(dst, 68001, 30, 4, "in")
            self.assertFalse(ok)
            demo = os.path.join(dst, "demo.out")
            self.write_fixture(dst)
            with open(demo, "a") as f:
                f.write("extra\n")
            self.write_sums(dst)
            ok, why = c.verify_against_rerun(dst, 68001, 30, 4, "in")
            self.assertFalse(ok)

    def test_sums_must_cover_exactly_folder_files(self):
        import commit_order_check as c
        with tempfile.TemporaryDirectory() as td:
            dst = self.copy_folder(td)
            self.strip_results(dst)
            self.write_fixture(dst)
            ok, why = c.check_sums(dst)
            self.assertTrue(ok, why)
            with open(os.path.join(dst, "extra.txt"), "w") as f:
                f.write("x\n")
            ok, why = c.check_sums(dst)
            self.assertFalse(ok)
            os.remove(os.path.join(dst, "extra.txt"))
            lines = open(os.path.join(dst, "SHA256SUMS")).read().splitlines()
            with open(os.path.join(dst, "SHA256SUMS"), "w") as f:
                f.write("\n".join(lines[1:]) + "\n")
            ok, why = c.check_sums(dst)
            self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
