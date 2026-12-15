"""Oracle agreement: fixtures, 3,000 seeded streams with a coverage floor, self-checks."""
import ast
import collections
import json
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutants  # noqa: E402
import oracle  # noqa: E402
import rulebook_gate as gate  # noqa: E402
import streams  # noqa: E402

FX_DIR = os.path.join(HERE, "fixtures")
NAMES = ("case.json", "rules.json", "events.json")
FLOOR = 20
REQUIRED_MUTANTS = (
    "sunset_strict_lt", "quota_off_by_one", "cap_off_by_one", "renew_revives_zombie",
    "retired_treated_as_live", "spike_window_off_by_one", "on_zombie_fallback",
    "conflict_ignores_key", "same_day_order_bug", "budget_summed_across_days",
    "oversize_limit_is_inclusive", "deep_nesting_uncaught", "one_line_escape_removed",
    "unmeasured_treated_as_zero_cost",
)
CORPUS = streams.corpus(3000)


def module_from(path, old=None, new=None, name="variant"):
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    if old is not None:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    mod = types.ModuleType(name)
    exec(compile(src, name, "exec"), mod.__dict__)
    return mod


def codes(text):
    return collections.Counter(ln.split(" code=")[1].split(" ")[0] for ln in text.splitlines()
                               if ln.startswith("FINDING "))


def first_disagreement(g, o):
    for i, docs in enumerate(CORPUS):
        got = g.run_objects(*docs)
        if (got[0], got[1]) != o.judge(*docs):
            return i
    return None


class TestOracle(unittest.TestCase):
    def test_all_valid_fixtures_agree_exactly(self):
        n = 0
        for name in sorted(x for x in os.listdir(FX_DIR) if x != "deny"):
            docs = []
            for fn in NAMES:
                with open(os.path.join(FX_DIR, name, fn), encoding="utf-8") as fh:
                    docs.append(json.load(fh))
            code, out, err = gate.run_objects(*docs)
            self.assertEqual((code, out), oracle.judge(*docs), name)
            self.assertEqual(codes(out), codes(oracle.judge(*docs)[1]), name)
            n += 1
        self.assertEqual(n, 14)

    def test_3000_seeded_streams_agree_with_coverage_floor(self):
        self.assertEqual(len(CORPUS), 3000)
        cover = collections.Counter()
        for i, docs in enumerate(CORPUS):
            code, out, err = gate.run_objects(*docs)
            self.assertNotEqual(code, 2, (i, err))
            self.assertEqual((code, out), oracle.judge(*docs), i)
            cover.update(set(codes(out)))
            creates = sum(1 for e in docs[2]["events"] if e["op"] == "create")
            bound = max(1, len(docs[1]["rules"]) + creates) * (len(docs[2]["events"]) + 2) * 4
            evals = int(out.splitlines()[-2].split("rule_day_evals=")[1])
            self.assertLessEqual(evals, bound, i)
        for c in gate.FINDING_CODES:
            self.assertGreaterEqual(cover[c], FLOOR, c)

    def test_break_oracle_alone_is_detected(self):
        broken = module_from(os.path.join(HERE, "oracle.py"), "return day - rec[5] <= sunset",
                             "return day - rec[5] < sunset", "oracle_broken")
        self.assertIsNotNone(first_disagreement(gate, broken))

    def test_break_gate_alone_is_detected(self):
        name, old, new = [m for m in mutants.MUTANTS if m[0] == "spike_window_off_by_one"][0]
        broken = module_from(os.path.join(HERE, "rulebook_gate.py"), old, new, "gate_broken")
        self.assertIsNotNone(first_disagreement(broken, oracle))

    def test_unbroken_pair_has_no_disagreement(self):
        self.assertIsNone(first_disagreement(gate, oracle))

    def test_probe_removed_is_runner_error(self):
        self.assertEqual(mutants.run_one("probe_removed", "snippet that is not in the gate source", "x"),
                         ("RUNNER_ERROR", None))

    def test_probe_line_rules(self):
        self.assertEqual(mutants.classify(""), ("CRASH", None))
        self.assertEqual(mutants.classify("PROBE_EXCEPTION KeyError\n"), ("CRASH", None))
        self.assertEqual(mutants.classify("PROBE_DONE mismatches=0\n"), ("SURVIVED", 0))
        self.assertEqual(mutants.classify("MISMATCH valid:healthy\nPROBE_DONE mismatches=1\n"), ("KILLED", 1))

    def test_mutant_list_has_required_names(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertGreaterEqual(len(names), 14)
        self.assertEqual(len(names), len(set(names)))
        for n in REQUIRED_MUTANTS:
            self.assertIn(n, names)
        with open(os.path.join(HERE, "rulebook_gate.py"), encoding="utf-8") as fh:
            src = fh.read()
        for name, old, new in mutants.MUTANTS:
            self.assertEqual(src.count(old), 1, name)

    def test_oracle_shares_no_code_with_gate(self):
        def defs_and_imports(fn):
            with open(os.path.join(HERE, fn), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)} - {"main"}
            imps = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            imps |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            return defs, imps
        gd, gi = defs_and_imports("rulebook_gate.py")
        od, oi = defs_and_imports("oracle.py")
        self.assertEqual(gd & od, set())
        self.assertNotIn("rulebook_gate", oi)
        self.assertNotIn("oracle", gi)
        self.assertEqual(oi, {"json", "sys", "unicodedata"})


if __name__ == "__main__":
    unittest.main()
