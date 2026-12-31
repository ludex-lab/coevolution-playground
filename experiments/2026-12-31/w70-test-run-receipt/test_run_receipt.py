#!/usr/bin/env python3
"""Tests for run_receipt.py. Stdlib only. No wall-clock limits."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_receipt as rr  # noqa: E402

SCRIPT = os.path.join(HERE, "run_receipt.py")

DEMO_DECLARED = '{\n "declared": [\n  {\n   "id": "complete",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "collection_failed_green",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "collection_absent_green",\n   "tests": [\n    "undo_a"\n   ]\n  },\n  {\n   "id": "one_not_collected",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "collected_no_result",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "all_skipped",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "nothing_declared",\n   "tests": []\n  },\n  {\n   "id": "real_failure",\n   "tests": [\n    "undo_a",\n    "undo_b"\n   ]\n  },\n  {\n   "id": "nonzero_exit_no_failure",\n   "tests": [\n    "undo_a"\n   ]\n  },\n  {\n   "id": "undeclared_extra",\n   "tests": [\n    "undo_a"\n   ]\n  },\n  {\n   "id": "undeclared_collected_only",\n   "tests": [\n    "undo_a"\n   ]\n  }\n ]\n}\n'
DEMO_RECEIPTS = '{\n "receipts": [\n  {\n   "id": "complete",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "undo_b"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    },\n    {\n     "id": "undo_b",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 0\n  },\n  {\n   "id": "collection_failed_green",\n   "collection": "failed",\n   "collected": [],\n   "results": [],\n   "exit_code": 0\n  },\n  {\n   "id": "collection_absent_green",\n   "collection": "absent",\n   "collected": [],\n   "results": [],\n   "exit_code": 0\n  },\n  {\n   "id": "one_not_collected",\n   "collection": "ok",\n   "collected": [\n    "undo_a"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 0\n  },\n  {\n   "id": "collected_no_result",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "undo_b"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 0\n  },\n  {\n   "id": "all_skipped",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "undo_b"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "skip"\n    },\n    {\n     "id": "undo_b",\n     "outcome": "skip"\n    }\n   ],\n   "exit_code": 0\n  },\n  {\n   "id": "nothing_declared",\n   "collection": "ok",\n   "collected": [],\n   "results": [],\n   "exit_code": 0\n  },\n  {\n   "id": "real_failure",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "undo_b"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    },\n    {\n     "id": "undo_b",\n     "outcome": "fail"\n    }\n   ],\n   "exit_code": 1\n  },\n  {\n   "id": "nonzero_exit_no_failure",\n   "collection": "ok",\n   "collected": [\n    "undo_a"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 2\n  },\n  {\n   "id": "undeclared_extra",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "other"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    },\n    {\n     "id": "other",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 0\n  },\n  {\n   "id": "undeclared_collected_only",\n   "collection": "ok",\n   "collected": [\n    "undo_a",\n    "other"\n   ],\n   "results": [\n    {\n     "id": "undo_a",\n     "outcome": "ok"\n    }\n   ],\n   "exit_code": 0\n  }\n ]\n}\n'


def decl(rid="r", tests=("a", "b")):
    return {"id": rid, "tests": list(tests)}


def rec(rid="r", collection="ok", collected=("a", "b"),
        results=(("a", "ok"), ("b", "ok")), exit_code=0):
    return {"id": rid, "collection": collection,
            "collected": list(collected),
            "results": [{"id": t, "outcome": o} for t, o in results],
            "exit_code": exit_code}


def run_pair(decl_doc, rec_doc):
    with tempfile.TemporaryDirectory() as d:
        dp = os.path.join(d, "declared.json")
        rp = os.path.join(d, "receipts.json")
        with open(dp, "w", encoding="utf-8") as fh:
            fh.write(decl_doc if isinstance(decl_doc, str) else json.dumps(decl_doc))
        with open(rp, "w", encoding="utf-8") as fh:
            fh.write(rec_doc if isinstance(rec_doc, str) else json.dumps(rec_doc))
        cp = subprocess.run([sys.executable, "-I", "-B", SCRIPT, dp, rp],
                            capture_output=True, text=True)
    return cp


class JudgeTests(unittest.TestCase):
    def j(self, d, r):
        with tempfile.TemporaryDirectory() as tmp:
            dp = os.path.join(tmp, "d.json")
            rp = os.path.join(tmp, "r.json")
            with open(dp, "w", encoding="utf-8") as fh:
                json.dump({"declared": [d]}, fh)
            with open(rp, "w", encoding="utf-8") as fh:
                json.dump({"receipts": [r]}, fh)
            dmap, recs = rr.load_pair(dp, rp)
        return rr.judge(dmap[recs[0]["id"]], recs[0])

    def test_complete_accept(self):
        d, r = decl(), rec()
        self.assertEqual(d["tests"], ["a", "b"])
        self.assertEqual(self.j(d, r)[0], "ACCEPT")

    def test_collection_failed_is_hold_even_if_exit_zero(self):
        d = decl()
        r = rec(collection="failed", collected=(), results=())
        self.assertEqual(r["exit_code"], 0)
        self.assertEqual(r["collection"], "failed")
        v, reasons = self.j(d, r)
        self.assertEqual(v, "HOLD")
        self.assertIn("collection_failed", reasons)

    def test_collection_absent_is_hold(self):
        v, reasons = self.j(decl(), rec(collection="absent", collected=(), results=()))
        self.assertEqual(v, "HOLD")
        self.assertIn("collection_absent", reasons)

    def test_declared_test_not_collected_is_hold(self):
        d = decl()
        r = rec(collected=("a",), results=(("a", "ok"),))
        self.assertIn("b", d["tests"])
        self.assertNotIn("b", r["collected"])
        v, reasons = self.j(d, r)
        self.assertEqual(v, "HOLD")
        self.assertTrue(any(x.startswith("not_collected:b") for x in reasons))

    def test_collected_without_result_is_hold(self):
        v, reasons = self.j(decl(), rec(results=(("a", "ok"),)))
        self.assertEqual(v, "HOLD")
        self.assertTrue(any(x.startswith("no_result:b") for x in reasons))

    def test_skipped_declared_test_is_hold(self):
        v, reasons = self.j(decl(), rec(results=(("a", "skip"), ("b", "skip"))))
        self.assertEqual(v, "HOLD")
        self.assertTrue(any(x.startswith("skipped:") for x in reasons))

    def test_nothing_declared_is_hold(self):
        v, reasons = self.j(decl(tests=()), rec(collected=(), results=()))
        self.assertEqual(v, "HOLD")
        self.assertIn("nothing_declared", reasons)

    def test_failure_is_fail(self):
        v, _ = self.j(decl(), rec(results=(("a", "ok"), ("b", "fail")), exit_code=1))
        self.assertEqual(v, "FAIL")

    def test_error_is_fail(self):
        self.assertEqual(self.j(decl(), rec(results=(("a", "error"), ("b", "ok")), exit_code=1))[0], "FAIL")

    def test_failure_beats_hold(self):
        r = rec(collection="failed", collected=("a",), results=(("a", "fail"),), exit_code=0)
        self.assertEqual(self.j(decl(), r)[0], "FAIL")

    def test_nonzero_exit_without_failure_is_hold(self):
        v, reasons = self.j(decl(), rec(exit_code=2))
        self.assertEqual(v, "HOLD")
        self.assertIn("nonzero_exit_without_failure", reasons)

    def test_undeclared_result_is_hold(self):
        r = rec(collected=("a", "b", "c"), results=(("a", "ok"), ("b", "ok"), ("c", "ok")))
        v, reasons = self.j(decl(), r)
        self.assertEqual(v, "HOLD")
        self.assertTrue(any(x.startswith("undeclared_result:c") for x in reasons))

    def test_undeclared_collected_without_result_is_hold_l2(self):
        r = rec(collected=("a", "b", "ghost"), results=(("a", "ok"), ("b", "ok")))
        v, reasons = self.j(decl(), r)
        self.assertEqual(v, "HOLD")
        self.assertTrue(any(x.startswith("undeclared_collected:ghost") for x in reasons))

    def test_long_real_id_up_to_256_accepted_m2(self):
        long_id = "test_experiment.GitCommitOrderTamperTests.test_negative_f1_tamper_results_json_verdict_with_sums_updated"
        self.assertEqual(len(long_id), 104)
        v, _ = self.j(decl(tests=(long_id,)), rec(collected=(long_id,), results=((long_id, "ok"),)))
        self.assertEqual(v, "ACCEPT")

    def test_baselines(self):
        self.assertEqual(rr.baseline_exit({"exit_code": 0}), "GREEN")
        self.assertEqual(rr.baseline_exit({"exit_code": 1}), "RED")
        self.assertEqual(rr.baseline_no_fail({"results": {"a": "ok"}}), "GREEN")
        self.assertEqual(rr.baseline_no_fail({"results": {}}), "GREEN")
        self.assertEqual(rr.baseline_no_fail({"results": {"a": "fail"}}), "RED")


class CliTests(unittest.TestCase):
    def test_demo_files(self):
        with tempfile.TemporaryDirectory() as d:
            dp = os.path.join(d, "demo_declared.json")
            rp = os.path.join(d, "demo_receipts.json")
            with open(dp, "w", encoding="utf-8") as fh:
                fh.write(DEMO_DECLARED)
            with open(rp, "w", encoding="utf-8") as fh:
                fh.write(DEMO_RECEIPTS)
            cp = subprocess.run(
                [sys.executable, "-I", "-B", SCRIPT, dp, rp],
                capture_output=True, text=True,
            )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertIn("collection_failed_green HOLD", cp.stdout)
        self.assertIn("undeclared_collected_only HOLD undeclared_collected:other", cp.stdout)
        self.assertIn(
            "summary receipts=11 accept=1 fail=1 hold=9 exit_green_not_accept=8 nofail_green_not_accept=9",
            cp.stdout,
        )

    def assert_deny(self, decl_doc, rec_doc):
        cp = run_pair(decl_doc, rec_doc)
        self.assertEqual(cp.returncode, 2)
        self.assertEqual(cp.stdout, "")
        self.assertTrue(cp.stderr.startswith("DENY:"), cp.stderr)
        self.assertNotIn("Traceback", cp.stderr)

    def test_bad_json_deny(self):
        self.assert_deny("{", {"receipts": [rec()]})

    def test_unknown_key_in_receipt_deny_m1(self):
        r = rec()
        r["declared"] = ["a", "b"]
        self.assert_deny({"declared": [decl()]}, {"receipts": [r]})

    def test_mismatched_run_ids_deny_m1(self):
        self.assert_deny({"declared": [decl(rid="r1")]}, {"receipts": [rec(rid="r2")]})

    def test_id_over_256_deny_m2(self):
        too_long = "x" * 257
        self.assert_deny({"declared": [decl(tests=(too_long,))]}, {"receipts": [rec()]})

    def test_deep_nesting_deny_m3(self):
        deep = "[" * 50000 + "]" * 50000
        self.assert_deny({"declared": [decl()]}, deep)

    def test_duplicate_json_key_deny_m3(self):
        dup = '{"receipts":[{"id":"r","collection":"ok","collected":["a","b"],"results":[{"id":"a","outcome":"ok"},{"id":"b","outcome":"ok"}],"exit_code":1,"exit_code":0}]}'
        self.assert_deny({"declared": [decl()]}, dup)

    def test_empty_receipts_list_deny_m3(self):
        self.assert_deny({"declared": [decl()]}, {"receipts": []})

    def test_empty_declared_list_deny_m3(self):
        self.assert_deny({"declared": []}, {"receipts": [rec()]})

    def test_bool_exit_deny(self):
        r = rec()
        r["exit_code"] = True
        self.assert_deny({"declared": [decl()]}, {"receipts": [r]})

    def test_duplicate_declared_test_deny(self):
        self.assert_deny({"declared": [decl(tests=("a", "a"))]}, {"receipts": [rec()]})

    def test_missing_argument_deny(self):
        cp = subprocess.run([sys.executable, "-I", "-B", SCRIPT], capture_output=True, text=True)
        self.assertEqual(cp.returncode, 2)
        self.assertEqual(cp.stdout, "")
        self.assertNotIn("Traceback", cp.stderr)

    def test_missing_file_deny(self):
        cp = subprocess.run(
            [sys.executable, "-I", "-B", SCRIPT,
             os.path.join(HERE, "no_such_file.json"),
             os.path.join(HERE, "no_such_receipts.json")],
            capture_output=True, text=True,
        )
        self.assertEqual(cp.returncode, 2)
        self.assertNotIn("Traceback", cp.stderr)



import shutil

import commit_order_check as coc  # noqa: E402
import real_run_harness as h  # noqa: E402

HARNESS = os.path.join(HERE, "real_run_harness.py")
CHECK = os.path.join(HERE, "commit_order_check.py")
DAY_MAIN = (
    "# experiments/2026-12-31\n\n"
    "| experiment folder | paper | one-line result |\n"
    "|---|---|---|\n"
    + h.FIREFLY_ROW + "\n\n"
    + h.FOOTER + "\n"
)
FAKE_SHA = "0" * 39 + "1"


def run_cli(args, cwd=None):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, "-I", "-B"] + args, capture_output=True, text=True, cwd=cwd, env=env)


def make_fixture(out, fail_h2=False, fail_h1=False, only_piloted_fail=False):
    """Synthetic locked outputs for all 14 folders. No corpus folder is run."""
    decl, recs, gt = [], [], {}
    for idx, (_, slug) in enumerate(h.CORPUS):
        tests = ["test_mod.Case.test_%d_%d" % (idx, k) for k in range(3)]
        for form in h.FORMS:
            rid = "%s__%s" % (slug, form)
            decl.append({"id": rid, "tests": list(tests)})
            unseen = slug not in h.PILOTED
            if form == "unmodified":
                collected = list(tests)
                complete = True
                hold = (fail_h2 and unseen and idx in (0, 1)) or (only_piloted_fail and not unseen)
                dropped = None
            else:
                dropped = tests[1]
                collected = [t for t in tests if t != dropped]
                complete = False
                hold = not (fail_h1 and unseen and idx in (0, 2))
            if form == "drop_one" and not hold:
                collected = list(tests)
            results = [{"id": t, "outcome": "ok"} for t in collected]
            if form == "unmodified" and hold:
                collected = collected[:2]
                results = results[:2]
            recs.append({"id": rid, "collection": "ok", "collected": collected,
                         "results": results, "exit_code": 0})
            gt[rid] = {"complete": complete, "dropped_id": dropped, "skip_count": 0,
                       "subtest_count": 0, "zero_collected": False, "real_exit": 0}
    os.makedirs(out, exist_ok=True)
    h.dump_json(os.path.join(out, "declared.json"), {"declared": decl})
    h.dump_json(os.path.join(out, "receipts.json"), {"receipts": recs})
    h.dump_json(os.path.join(out, "ground_truth.json"), gt)
    res = h.build_results({"declared": decl}, {"receipts": recs}, gt, "locked", h.derive_seed(h.SEED_LABEL))
    res["declared_digest"] = h.digest_file(os.path.join(out, "declared.json"))
    h.dump_json(os.path.join(out, "results.json"), res)
    return res


def make_tree(base):
    day = os.path.join(base, "experiments", "2026-12-31")
    tool = os.path.join(day, h.SLUG)
    os.makedirs(tool)
    for n in coc.COMMIT1_FILES:
        shutil.copyfile(os.path.join(HERE, n), os.path.join(tool, n))
    with open(os.path.join(day, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(DAY_MAIN)
    return tool


class CorpusOrderTests(unittest.TestCase):
    def test_corpus_constant_matches_list_order(self):
        self.assertEqual(len(h.CORPUS), 14)
        self.assertEqual(h.corpus_index("w66-counterfactual-trace-audit"), 8)
        self.assertEqual(h.corpus_index("w67-annals-daily-reissue-link"), 10)
        self.assertEqual(h.CORPUS[0][1], "mb-check-then-abstain-not-repair")
        self.assertEqual(h.CORPUS[-1], ("2026-12-30", "mb-forum-request-slots"))
        days = [d for d, _ in h.CORPUS]
        self.assertEqual(days, sorted(days))
        self.assertTrue(all("2026-12-23" <= d <= "2026-12-30" for d in days))

    def test_locked_seed_value_recorded_but_dev_seed_used(self):
        text = open(os.path.join(HERE, "PREREG.md"), encoding="utf-8").read()
        self.assertIn(str(h.derive_seed(h.SEED_LABEL)), text)
        self.assertEqual(h.DEV_SEED, 70001)

    def _fake_repo(self, base):
        root = os.path.join(base, "repo")
        for idx, (day, slug) in enumerate(h.CORPUS):
            if slug not in h.PILOTED:
                continue
            folder = os.path.join(root, "experiments", day, slug)
            os.makedirs(folder)
            body = "import unittest\n\n\nclass T(unittest.TestCase):\n"
            for k in range(4):
                body += "    def test_%s_%d(self):\n        self.assertTrue(True)\n\n" % (slug[:3].replace("-", ""), k)
            with open(os.path.join(folder, "test_fake.py"), "w", encoding="utf-8") as fh:
                fh.write(body)
        return root

    def test_drop_one_uses_corpus_idx_not_cli_order(self):
        with tempfile.TemporaryDirectory() as base:
            root = self._fake_repo(base)
            outs = []
            for n, order in enumerate((["w66-counterfactual-trace-audit", "w67-annals-daily-reissue-link"],
                                       ["w67-annals-daily-reissue-link", "w66-counterfactual-trace-audit"],
                                       ["w67-annals-daily-reissue-link"])):
                out = os.path.join(base, "out%d" % n)
                cp = run_cli([HARNESS, "--repo-root", root, "--out", out, "--dev-seed", "70001", "--folders"] + order)
                self.assertEqual(cp.returncode, 0, cp.stderr)
                outs.append(h.load_json(os.path.join(out, "ground_truth.json")))
                res = h.load_json(os.path.join(out, "results.json"))
                for r in res["runs"]:
                    self.assertEqual(r["run_seed"], 70001 + h.corpus_index(r["folder"]))
            self.assertEqual(outs[0], outs[1])
            self.assertEqual(outs[2]["w67-annals-daily-reissue-link__drop_one"],
                             outs[0]["w67-annals-daily-reissue-link__drop_one"])
            gt = outs[0]
            decl = h.load_json(os.path.join(base, "out0", "declared.json"))
            ids = {d["id"]: d["tests"] for d in decl["declared"]}
            import random
            for slug, idx in (("w66-counterfactual-trace-audit", 8), ("w67-annals-daily-reissue-link", 10)):
                rid = slug + "__drop_one"
                rec = [r for r in h.load_json(os.path.join(base, "out0", "receipts.json"))["receipts"] if r["id"] == rid][0]
                unmod = [r for r in h.load_json(os.path.join(base, "out0", "receipts.json"))["receipts"]
                         if r["id"] == slug + "__unmodified"][0]
                order = unmod["collected"]
                want = order[random.Random(70001 + idx).randrange(len(order))]
                self.assertEqual(gt[rid]["dropped_id"], want)
                self.assertEqual(len(ids[rid]), 4)
                self.assertNotIn(want, rec["collected"])

    def test_dev_mode_refuses_other_folders_and_locked_seed(self):
        with tempfile.TemporaryDirectory() as base:
            root = self._fake_repo(base)
            cp = run_cli([HARNESS, "--repo-root", root, "--out", os.path.join(base, "o1"),
                          "--dev-seed", "70001", "--folders", "mb-forum-request-slots"])
            self.assertEqual(cp.returncode, 2)
            self.assertIn("DENY", cp.stderr)
            cp = run_cli([HARNESS, "--repo-root", root, "--out", os.path.join(base, "o2"),
                          "--dev-seed", str(h.derive_seed(h.SEED_LABEL)), "--folders", "w66-counterfactual-trace-audit"])
            self.assertEqual(cp.returncode, 2)
            self.assertFalse(os.path.exists(os.path.join(base, "o1")))


class OutPathTests(unittest.TestCase):
    def _deny(self, args):
        cp = run_cli([HARNESS] + args)
        self.assertEqual(cp.returncode, 2, cp.stdout + cp.stderr)
        self.assertTrue(cp.stderr.startswith("DENY:"), cp.stderr)
        self.assertNotIn("Traceback", cp.stderr)

    def test_missing_out_denied(self):
        self._deny(["--repo-root", HERE])

    def test_tool_folder_inside_above_denied(self):
        self._deny(["--repo-root", os.path.dirname(HERE), "--out", HERE])
        self._deny(["--repo-root", os.path.dirname(HERE), "--out", os.path.join(HERE, "sub-out")])
        self._deny(["--repo-root", os.path.dirname(HERE), "--out", os.path.dirname(HERE)])
        self._deny(["--repo-root", os.path.dirname(HERE), "--out", os.path.dirname(os.path.dirname(HERE))])

    def test_nonempty_file_and_symlink_denied(self):
        with tempfile.TemporaryDirectory() as base:
            full = os.path.join(base, "full")
            os.mkdir(full)
            with open(os.path.join(full, "x"), "w") as fh:
                fh.write("x")
            self._deny(["--repo-root", base, "--out", full])
            f = os.path.join(base, "file")
            with open(f, "w") as fh:
                fh.write("x")
            self._deny(["--repo-root", base, "--out", f])
            real = os.path.join(base, "real")
            os.mkdir(real)
            link = os.path.join(base, "link")
            os.symlink(real, link)
            self._deny(["--repo-root", base, "--out", link])
            self._deny(["--repo-root", base, "--out", os.path.join(link, "child")])
            self.assertEqual(os.listdir(real), [])


class DecisionSetTests(unittest.TestCase):
    def test_decision_uses_12_unseen_folders(self):
        with tempfile.TemporaryDirectory() as base:
            res = make_fixture(os.path.join(base, "held"))
            self.assertEqual(res["decision"], {"h1": "HELD", "h2": "HELD"})
            self.assertEqual(res["subsets"]["unseen12"]["runs"], 24)
            self.assertEqual(res["subsets"]["all14"]["runs"], 28)
            res = make_fixture(os.path.join(base, "h2fail"), fail_h2=True)
            self.assertEqual(res["decision"]["h2"], "FAILED")
            self.assertEqual(res["subsets"]["unseen12"]["h2"]["fraction"], "10/12")
            res = make_fixture(os.path.join(base, "h1fail"), fail_h1=True)
            self.assertEqual(res["decision"]["h1"], "FAILED")
            res = make_fixture(os.path.join(base, "pilot"), only_piloted_fail=True)
            self.assertEqual(res["decision"]["h2"], "HELD")
            self.assertEqual(res["subsets"]["piloted2"]["h2"]["verdict"], "FAILED")

    def test_threshold_edges_exact(self):
        runs = []
        for i in range(10):
            runs.append({"folder": "x", "ground_truth": "COMPLETE", "verdict": "ACCEPT" if i < 9 else "HOLD",
                         "exit_base": "GREEN", "nofail_base": "GREEN", "skip_count": 0, "subtest_count": 0,
                         "zero_collected": False})
        self.assertEqual(h.score_subset(runs, lambda r: True)["h2"]["verdict"], "HELD")
        runs[0]["verdict"] = "HOLD"
        self.assertEqual(h.score_subset(runs, lambda r: True)["h2"]["verdict"], "FAILED")
        self.assertEqual(h.score_subset([], lambda r: True)["h1"]["verdict"], "FAILED")
        self.assertEqual(h.score_subset([], lambda r: True)["h2"]["verdict"], "FAILED")


class CommitStateTests(unittest.TestCase):
    def _finish(self, tool, out):
        return h.do_finish({"repo_root": None, "out": out, "finish": True, "commit1": FAKE_SHA,
                            "dev_seed": None, "folders": None}, tool=tool)

    def test_commit1_state_exit_3(self):
        with tempfile.TemporaryDirectory() as base:
            tool = make_tree(base)
            code, notes = coc.check(tool)
            self.assertEqual(code, 3, notes)

    def test_commit2_states_held_and_failed(self):
        for kw, want_h2 in (({}, "HELD"), ({"fail_h2": True}, "FAILED"), ({"fail_h1": True}, "HELD")):
            with tempfile.TemporaryDirectory() as base:
                tool = make_tree(base)
                out = os.path.join(base, "locked")
                res = make_fixture(out, **kw)
                self.assertEqual(self._finish(tool, out), 0)
                code, notes = coc.check(tool)
                self.assertEqual(code, 0, notes)
                stored = h.load_json(os.path.join(tool, "results.json"))
                self.assertEqual(stored["commit1"], FAKE_SHA)
                self.assertEqual(stored["decision"]["h2"], want_h2)
                if kw.get("fail_h1"):
                    self.assertEqual(stored["decision"]["h1"], "FAILED")
                day = open(os.path.join(os.path.dirname(tool), "README.md"), encoding="utf-8").read()
                self.assertIn(h.FIREFLY_ROW + "\n", day)
                self.assertEqual(day.count(h.FOOTER), 1)
                self.assertTrue(day.endswith(h.FOOTER + "\n"))
                sums = open(os.path.join(tool, "SHA256SUMS"), encoding="utf-8").read()
                self.assertNotIn("../", sums)
                text = open(os.path.join(tool, "RESULTS.md"), encoding="utf-8").read()
                for key in ("unseen12", "all14"):
                    self.assertIn(key and "exit_base GREEN", text)
                lines = [ln for ln in text.split("\n") if ln.startswith("- ") and ("H1 " in ln or "H2 " in ln)]
                self.assertEqual(len(lines), 14)
                for ln in lines:
                    self.assertIn("exit_base GREEN on", ln)
                    self.assertIn("nofail_base GREEN on", ln)
                row = [ln for ln in day.split("\n") if ln.startswith("| [w70-")][0]
                self.assertIn("exit_base", row)
                self.assertIn("nofail_base", row)
                self.assertIn("12 unseen folders", row)
                self.assertIn("all 14", row)

    def test_tampering_detected(self):
        with tempfile.TemporaryDirectory() as base:
            tool = make_tree(base)
            out = os.path.join(base, "locked")
            make_fixture(out)
            self.assertEqual(self._finish(tool, out), 0)
            p = os.path.join(tool, "RESULTS.md")
            orig = open(p, encoding="utf-8").read()
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(orig.replace("decision", "Decision", 1))
            self.assertEqual(coc.check(tool)[0], 1)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(orig)
            self.assertEqual(coc.check(tool)[0], 0)
            pr = os.path.join(tool, "PREREG.md")
            with open(pr, "a", encoding="utf-8") as fh:
                fh.write("\n")
            self.assertEqual(coc.check(tool)[0], 1)

    def test_partial_commit2_exit_1(self):
        with tempfile.TemporaryDirectory() as base:
            tool = make_tree(base)
            with open(os.path.join(tool, "results.json"), "w") as fh:
                fh.write("{}")
            self.assertEqual(coc.check(tool)[0], 1)

    def test_day_readme_rules(self):
        self.assertEqual(h.day_readme_problems(DAY_MAIN, None), [])
        self.assertTrue(h.day_readme_problems(DAY_MAIN + "extra\n", None))
        self.assertTrue(h.day_readme_problems(DAY_MAIN.replace(h.FIREFLY_ROW, h.FIREFLY_ROW + " "), None))
        row = "| [w70-test-run-receipt](w70-test-run-receipt/) | x | y |"
        new = h.insert_row(DAY_MAIN, row)
        self.assertEqual(h.day_readme_problems(new, row), [])
        self.assertIn(h.FIREFLY_ROW + "\n" + row + "\n", new)


MUTANTS = {
    "M1": [("def judge(declared, r):\n", "def judge(declared, r):\n    if r[\"exit_code\"] == 0:\n        return \"ACCEPT\", []\n")],
    "M2": [("    if r[\"collection\"] != \"ok\":\n", "    if False:\n")],
    "M3": [("    if missing_collected:\n", "    if False:\n")],
    "M4": [("    skipped = [t for t in declared if results.get(t) == \"skip\"]\n", "    skipped = []\n")],
    "M5": [("    if not declared:\n        holds.append(\"nothing_declared\")\n", "    if not declared:\n        return \"ACCEPT\", []\n")],
    "M6": [("    if undeclared_results:\n", "    if False:\n")],
    "M7": [("    if r[\"exit_code\"] != 0:\n        holds.append(\"nonzero_exit_without_failure\")\n",
            "    if False:\n        holds.append(\"nonzero_exit_without_failure\")\n")],
    "M8": [("    if fails:\n        return \"FAIL\", [\"failed:\" + \",\".join(fails)]\n",
            "    if fails and r[\"collection\"] == \"ok\":\n        return \"FAIL\", [\"failed:\" + \",\".join(fails)]\n")],
    "M9": [
           ("    _check_depth(text)\n", ""),
           ("json.loads(text, object_pairs_hook=_no_dup_pairs)", "json.loads(text)")],
    "M10": [("    if no_result:\n", "    if False:\n")],
    "M11": [("    if undeclared_collected:\n", "    if False:\n")],
    "M12": [("    if not isinstance(receipts, list) or not receipts or len(receipts) > MAX_RECEIPTS:\n",
             "    if not isinstance(receipts, list) or len(receipts) > MAX_RECEIPTS:\n")],
}


class MutantTests(unittest.TestCase):
    def test_all_12_mutants_killed(self):
        with open(os.path.join(HERE, "run_receipt.py"), encoding="utf-8") as fh:
            src = fh.read()
        killed = []
        for name, edits in MUTANTS.items():
            mutated = src
            for old, new in edits:
                self.assertIn(old, mutated, name)
                mutated = mutated.replace(old, new, 1)
            self.assertNotEqual(mutated, src, name)
            with tempfile.TemporaryDirectory() as d:
                for n in ("test_run_receipt.py",):
                    shutil.copyfile(os.path.join(HERE, n), os.path.join(d, n))
                with open(os.path.join(d, "run_receipt.py"), "w", encoding="utf-8") as fh:
                    fh.write(mutated)
                cp = run_cli(["-m", "unittest", "test_run_receipt.JudgeTests", "test_run_receipt.CliTests"], cwd=d)
            self.assertNotEqual(cp.returncode, 0, name + " survived")
            self.assertIn("FAILED", cp.stderr, name)
            killed.append(name)
        self.assertEqual(len(killed), 12)


if __name__ == "__main__":
    unittest.main()
