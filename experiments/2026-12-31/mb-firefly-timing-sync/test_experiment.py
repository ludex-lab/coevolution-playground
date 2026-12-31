"""Unit tests for mb-firefly-timing-sync. Uses test seeds and hand-made traces only."""
import inspect
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

import commit_order_check  # noqa: E402
import firefly_sim as fs  # noqa: E402

COMMIT1_NAMES = sorted(commit_order_check.COMMIT1_FILES)


def hand_trace(a_slot, hits, other_slot):
    """Rounds 11-20 all use a_slot; among rounds 21-30, the first hits use modal slot a_slot."""
    trace = []
    for r in range(1, 31):
        if 11 <= r <= 20:
            slot = a_slot
        elif 21 <= r <= 30:
            slot = a_slot if r - 20 <= hits else other_slot
        else:
            slot = other_slot
        trace.append(tuple([slot] * fs.N_AGENTS))
    return tuple(trace)


class TempDir:
    def __enter__(self):
        self.path = os.path.realpath(tempfile.mkdtemp(prefix="firefly-test-"))
        return self.path

    def __exit__(self, *exc):
        shutil.rmtree(self.path, ignore_errors=True)
        return False


def run_quiet(cmd, cwd=None):
    return subprocess.run(
        cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120,
    ).returncode


class SimulationTests(unittest.TestCase):
    def test_deterministic_replay(self):
        for seed in fs.test_seeds(5):
            first = fs._simulate_pair(seed)
            second = fs._simulate_pair(seed)
            self.assertIsNot(first, second)
            self.assertEqual(first, second)
            self.assertEqual(first, fs.simulate_pair(seed))

    def test_shape_and_range(self):
        for seed in fs.test_seeds(5):
            pair = fs.simulate_pair(seed)
            self.assertEqual(sorted(pair), ["coupling", "shared"])
            for arm in fs.ARMS:
                trace = pair[arm]
                self.assertEqual(len(trace), 30)
                for row in trace:
                    self.assertEqual(len(row), 12)
                    for c in row:
                        self.assertTrue(0 <= c <= 7)

    def test_arms_share_personal_slots_and_draws(self):
        old_c, old_s = fs.COUPLING_CUT, fs.SHARED_CUT
        try:
            fs.COUPLING_CUT, fs.SHARED_CUT = 0, 0
            for seed in fs.test_seeds(5):
                pair = fs.simulate_pair(seed)
                self.assertEqual(pair["coupling"], pair["shared"])
        finally:
            fs.COUPLING_CUT, fs.SHARED_CUT = old_c, old_s

    def test_modal_tie_goes_to_lowest_slot(self):
        self.assertEqual(fs.modal_slot([3, 3, 5, 5, 1]), 3)
        self.assertEqual(fs.modal_slot([6, 2]), 2)

    def test_round_one_uses_personal_slot_mode(self):
        old_c = fs.COUPLING_CUT
        try:
            fs.COUPLING_CUT = fs.DRAW_MOD
            seed = fs.test_seeds(1)[0]
            rng = random.Random(seed)
            personal = [rng.randrange(8) for _ in range(12)]
            expected = fs.modal_slot(personal)
            for row in fs.simulate_pair(seed)["coupling"]:
                self.assertEqual(set(row), {expected})
        finally:
            fs.COUPLING_CUT = old_c


class StatisticTests(unittest.TestCase):
    def test_decision_rule_at_three_quarters(self):
        self.assertEqual(fs.label_from_s(Fraction(3, 4)), "shared")
        self.assertEqual(fs.label_from_s(Fraction(3, 4) - Fraction(1, 1000)), "coupling")
        self.assertEqual(fs.label_from_s(Fraction(7, 10)), "coupling")
        self.assertEqual(fs.label_from_s(Fraction(8, 10)), "shared")

    def test_hand_made_trace_seven_of_ten(self):
        trace = hand_trace(4, 7, 6)
        self.assertEqual(fs.statistic_a(trace), 4)
        self.assertEqual(fs.statistic_s(trace), Fraction(7, 10))
        self.assertEqual(fs.classify(trace), "coupling")

    def test_hand_made_trace_eight_of_ten(self):
        trace = hand_trace(4, 8, 6)
        self.assertEqual(fs.statistic_s(trace), Fraction(8, 10))
        self.assertEqual(fs.classify(trace), "shared")

    def test_s_never_three_quarters_on_traces(self):
        for hits in range(11):
            self.assertNotEqual(Fraction(hits, 10), Fraction(3, 4))

    def test_statistic_a_tie_goes_to_lowest_slot(self):
        trace = []
        for r in range(1, 31):
            if 11 <= r <= 20:
                row = [2] * 6 + [5] * 6
            else:
                row = [5] * 12
            trace.append(tuple(row))
        self.assertEqual(fs.statistic_a(tuple(trace)), 2)
        self.assertEqual(fs.statistic_s(tuple(trace)), Fraction(0))

    def test_duplicate_trace_same_label(self):
        for seed in fs.test_seeds(5):
            for trace in fs.simulate_pair(seed).values():
                duplicate = [[c for c in row] for row in trace]
                self.assertIsNot(duplicate, trace)
                self.assertEqual(fs.classify(trace), fs.classify(duplicate))

    def test_classifier_signature_and_globals(self):
        params = list(inspect.signature(fs.classify).parameters)
        self.assertEqual(params, ["trace"])
        seen = set()
        stack = [fs.classify]
        banned = {"simulate_pair", "locked_seeds", "test_seeds", "batch_seeds", "ARMS", "derive_seed", "random"}
        while stack:
            fn = stack.pop()
            if fn.__name__ in seen:
                continue
            seen.add(fn.__name__)
            for name in fn.__code__.co_names:
                self.assertNotIn(name, banned)
                obj = fn.__globals__.get(name)
                if inspect.isfunction(obj) and obj.__module__ == fs.__name__:
                    stack.append(obj)
        self.assertIn("statistic_s", seen)

    def test_concentration_and_persistence(self):
        trace = hand_trace(4, 8, 6)
        self.assertEqual(fs.concentration(trace), Fraction(1))
        self.assertEqual(fs.persistence(trace), Fraction(18, 19))
        for seed in fs.test_seeds(3):
            for trace in fs.simulate_pair(seed).values():
                self.assertTrue(Fraction(1, 8) <= fs.concentration(trace) <= 1)
                self.assertEqual((fs.persistence(trace) * 19).denominator, 1)


class SanityTests(unittest.TestCase):
    def test_sanity_checks_hold_on_test_seeds(self):
        seeds = fs.test_seeds(3)
        checks = fs.sanity_checks(seeds, fs.trace_rows(seeds))
        self.assertEqual(len(checks), 8)
        self.assertTrue(all(checks.values()), checks)

    def test_sanity_checks_detect_broken_data(self):
        import copy
        from unittest import mock
        seeds = fs.test_seeds(3)
        rows = fs.trace_rows(seeds)

        calls = []
        real = fs._simulate_pair

        def changing(seed):
            calls.append(seed)
            pair = copy.deepcopy(real(seed))
            if len(calls) % 2 == 0:
                pair["coupling"] = tuple([tuple([0] * 12)] * 30)
                if pair == real(seed):
                    pair["coupling"] = tuple([tuple([1] * 12)] * 30)
            return pair

        with mock.patch.object(fs, "_simulate_pair", side_effect=changing):
            self.assertFalse(fs.sanity_checks(seeds, rows)["deterministic_replay"])
        self.assertEqual(len(calls), 6)

        broken = copy.deepcopy(rows)
        broken[0]["trace"] = broken[0]["trace"] + (broken[0]["trace"][-1],)
        self.assertFalse(fs.sanity_checks(seeds, broken)["choices_in_range_with_shape"])
        broken = copy.deepcopy(rows)
        first_row = list(broken[0]["trace"][0])
        first_row[0] = 8
        broken[0]["trace"] = (tuple(first_row),) + broken[0]["trace"][1:]
        self.assertFalse(fs.sanity_checks(seeds, broken)["choices_in_range_with_shape"])

        with mock.patch.object(fs, "statistic_s", return_value=Fraction(1)):
            checks = fs.sanity_checks(seeds, rows)
            self.assertFalse(checks["hand_made_seven_of_ten"])
            self.assertFalse(checks["hand_made_eight_of_ten"])
        with mock.patch.object(fs, "label_from_s", return_value="coupling"):
            self.assertFalse(fs.sanity_checks(seeds, rows)["rule_at_three_quarters"])
        with mock.patch.object(fs, "label_from_s", return_value="shared"):
            self.assertFalse(fs.sanity_checks(seeds, rows)["rule_just_below_three_quarters"])

    def test_classifier_check_follows_helper_functions(self):
        namespace = dict(fs.__dict__)
        exec("def helper(trace):\n    return ARMS[0]\ndef outer(trace):\n    return helper(trace)\n", namespace)
        for name in ("helper", "outer"):
            namespace[name].__module__ = fs.__name__
        self.assertFalse(fs.classifier_reads_choices_only(namespace["outer"]))
        self.assertTrue(fs.classifier_reads_choices_only())

        from unittest import mock
        seeds = fs.test_seeds(2)
        rows = fs.trace_rows(seeds)
        real = fs.classify

        def list_sensitive(trace):
            return "different" if isinstance(trace, list) else real(trace)

        with mock.patch.object(fs, "classify", side_effect=list_sensitive):
            with mock.patch.object(fs, "classifier_reads_choices_only", return_value=True):
                self.assertFalse(fs.sanity_checks(seeds, rows)["duplicate_trace_same_label"])

    def test_generated_text_order_and_endings(self):
        files, day, summ = fs.generate_outputs(fs.test_seeds(4))
        line = fs.outcome_sentence("H1", summ)
        self.assertTrue(line.startswith("H1 %s: accuracy " % summ["outcome"]))
        self.assertIn("## Result\n\n" + line, files["README.md"])
        self.assertTrue(files["README.md"].endswith("\nImplementation complete, not self-verified.\n"))
        self.assertIn(line, day)
        self.assertIn("Prior HELD rate", files["RESULTS.md"])
        for name in ("results.json", "calibration.json", "audit.json"):
            self.assertNotIn("\\u0073", files[name])
            self.assertIn("shared", files[name])
        batches = json.loads(files["audit.json"])["batches"]
        self.assertEqual([b["batch"] for b in batches], list(range(40)))


class SeedTests(unittest.TestCase):
    def test_seed_groups_disjoint_and_above_offset(self):
        groups = fs.all_seed_groups()
        self.assertEqual(len(groups), 82)
        seen = set()
        for seeds in groups.values():
            self.assertEqual(len(seeds), 80)
            for s in seeds:
                self.assertGreater(s, 10 ** 9)
                self.assertNotIn(s, seen)
                seen.add(s)
        for small in list(range(1000, 1080)) + list(range(2000, 2080)):
            self.assertNotIn(small, seen)

    def test_seed_derivation_is_stable(self):
        self.assertEqual(fs.derive_seed("abc"), fs.derive_seed("abc"))
        self.assertNotEqual(fs.derive_seed("abc"), fs.derive_seed("abd"))


class ReferenceTests(unittest.TestCase):
    def test_fit_tie_breaks(self):
        samples = [(Fraction(1, 2), "shared"), (Fraction(1, 2), "coupling")]
        t, d, c = fs.fit_reference(samples)
        self.assertEqual((t, d, c), (Fraction(1, 2), ">=", 1))

    def test_refit_on_calibration_reproduces_frozen_values(self):
        conc, pers = [], []
        for b in range(fs.N_BATCHES):
            for row in fs.trace_rows(fs.batch_seeds("calibration", b)):
                conc.append((row["conc"], row["arm"]))
                pers.append((row["pers"], row["arm"]))
        t, d, _ = fs.fit_reference(conc)
        self.assertEqual((t, d), (fs.CONC_THRESHOLD, fs.CONC_DIRECTION))
        t, d, _ = fs.fit_reference(pers)
        self.assertEqual((t, d), (fs.PERS_THRESHOLD, fs.PERS_DIRECTION))

    def test_reference_directions(self):
        self.assertEqual(fs.apply_reference(Fraction(19, 40), Fraction(19, 40), "<"), "coupling")
        self.assertEqual(fs.apply_reference(Fraction(18, 40), Fraction(19, 40), "<"), "shared")
        self.assertEqual(fs.apply_reference(Fraction(1, 2), Fraction(1, 2), ">="), "shared")


class OutputPathTests(unittest.TestCase):
    def run_cli(self, args):
        return run_quiet([sys.executable, "-I", "-B", os.path.join(HERE, "run_experiment.py")] + args)

    def test_missing_argument_denied(self):
        self.assertEqual(self.run_cli([]), 2)

    def test_unknown_argument_denied(self):
        with TempDir() as tmp:
            target = os.path.join(tmp, "o")
            self.assertEqual(self.run_cli(["--out", target, "--extra"]), 2)
            self.assertEqual(self.run_cli(["--output", target]), 2)
            self.assertEqual(self.run_cli(["--o", target]), 2)
            self.assertFalse(os.path.exists(target))

    def test_tool_folder_inside_and_above_denied(self):
        self.assertEqual(self.run_cli(["--out", HERE]), 2)
        inside = os.path.join(HERE, "new-out")
        self.assertEqual(self.run_cli(["--out", inside]), 2)
        self.assertFalse(os.path.exists(inside))
        self.assertEqual(self.run_cli(["--out", os.path.dirname(HERE)]), 2)
        self.assertEqual(self.run_cli(["--out", os.path.dirname(os.path.dirname(HERE))]), 2)

    def test_non_empty_dir_and_existing_file_denied(self):
        with TempDir() as tmp:
            full = os.path.join(tmp, "full")
            os.mkdir(full)
            with open(os.path.join(full, "x.txt"), "w") as fh:
                fh.write("x")
            self.assertEqual(self.run_cli(["--out", full]), 2)
            self.assertEqual(os.listdir(full), ["x.txt"])
            f = os.path.join(tmp, "file")
            with open(f, "w") as fh:
                fh.write("x")
            self.assertEqual(self.run_cli(["--out", f]), 2)

    def test_symlink_in_path_denied(self):
        with TempDir() as tmp:
            real = os.path.join(tmp, "real")
            os.mkdir(real)
            link = os.path.join(tmp, "link")
            os.symlink(real, link)
            self.assertEqual(self.run_cli(["--out", link]), 2)
            self.assertEqual(self.run_cli(["--out", os.path.join(link, "o")]), 2)
            self.assertEqual(os.listdir(real), [])
            dangling = os.path.join(tmp, "dangling")
            os.symlink(os.path.join(tmp, "nowhere"), dangling)
            self.assertEqual(self.run_cli(["--out", dangling]), 2)

    def test_check_out_accepts_new_and_empty_folder(self):
        with TempDir() as tmp:
            self.assertIsNone(fs.check_out(os.path.join(tmp, "new"), HERE))
            empty = os.path.join(tmp, "empty")
            os.mkdir(empty)
            self.assertIsNone(fs.check_out(empty, HERE))
            self.assertIsNotNone(fs.check_out(os.path.join(tmp, "missing", "new"), HERE))

    def test_parse_args(self):
        self.assertEqual(fs.parse_args(["--out", "x"]), "x")
        self.assertEqual(fs.parse_args(["--out=x"]), "x")
        self.assertIsNone(fs.parse_args(["--out"]))
        self.assertIsNone(fs.parse_args(["--out="]))
        self.assertIsNone(fs.parse_args([]))


def make_commit1_copy(tmp):
    folder = os.path.join(tmp, "experiments", "2026-12-31", fs.FOLDER_NAME)
    os.makedirs(folder)
    for name in COMMIT1_NAMES:
        shutil.copyfile(os.path.join(HERE, name), os.path.join(folder, name))
    return folder


class CommitOrderTests(unittest.TestCase):
    def test_commit1_state_exit_3(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            code, _ = commit_order_check.check(folder, fs.test_seeds(2))
            self.assertEqual(code, 3)

    def test_changed_prereg_rejected(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            with open(os.path.join(folder, "PREREG.md"), "a") as fh:
                fh.write("\nextra\n")
            code, _ = commit_order_check.check(folder, fs.test_seeds(2))
            self.assertEqual(code, 1)

    def test_commit2_state_with_test_seeds(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            seeds = fs.test_seeds(4)
            fs.write_outputs(folder, seeds)
            code, msg = commit_order_check.check(folder, seeds)
            self.assertEqual((code, msg), (0, "commit-2 state"))
            day = os.path.join(os.path.dirname(folder), "README.md")
            with open(day) as fh:
                text = fh.read()
            header = "# experiments/2026-12-31\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n"
            self.assertTrue(text.startswith(header))
            self.assertTrue(text.endswith("\n\n" + fs.FOOTER + "\n"))
            row = "| [other](other/) | [arXiv 0000.00000](https://arxiv.org/abs/0000.00000) | other row |\n"
            added = text.replace("\n\n" + fs.FOOTER, "\n" + row + "\n" + fs.FOOTER)
            with open(day, "w") as fh:
                fh.write(added)
            code, msg = commit_order_check.check(folder, seeds)
            self.assertEqual(code, 0, msg)
            rebuilt = fs.build_day_readme(added, fs.day_row(fs.summarize(fs.trace_rows(seeds))))
            self.assertEqual(rebuilt.count(fs.ROW_PREFIX), 1)
            self.assertIn(row, rebuilt)
            self.assertEqual(rebuilt.count(fs.FOOTER), 1)
            self.assertEqual(rebuilt, added)

    def test_commit2_tampering_detected(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            seeds = fs.test_seeds(4)
            fs.write_outputs(folder, seeds)
            with open(os.path.join(folder, "RESULTS.md"), "a") as fh:
                fh.write("extra\n")
            code, _ = commit_order_check.check(folder, seeds)
            self.assertEqual(code, 1)

    def test_commit2_day_readme_problems_detected(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            seeds = fs.test_seeds(4)
            fs.write_outputs(folder, seeds)
            day = os.path.join(os.path.dirname(folder), "README.md")
            with open(day) as fh:
                text = fh.read()
            with open(day, "w") as fh:
                fh.write(text + fs.FOOTER + "\n")
            self.assertEqual(commit_order_check.check(folder, seeds)[0], 1)
            with open(day, "w") as fh:
                fh.write(text.replace("\n\n" + fs.FOOTER, "\n" + "<" * 7 + " head\n\n" + fs.FOOTER))
            self.assertEqual(commit_order_check.check(folder, seeds)[0], 1)
            row_line = [ln for ln in text.split("\n") if ln.startswith(fs.ROW_PREFIX)][0]
            with open(day, "w") as fh:
                fh.write(text.replace(row_line + "\n", row_line + "\n" + row_line + "\n"))
            self.assertEqual(commit_order_check.check(folder, seeds)[0], 1)

    def test_sums_cover_exactly_folder_files(self):
        with TempDir() as tmp:
            folder = make_commit1_copy(tmp)
            fs.write_outputs(folder, fs.test_seeds(2))
            with open(os.path.join(folder, "SHA256SUMS")) as fh:
                names = sorted(ln.split("  ", 1)[1].strip() for ln in fh if ln.strip())
            expected = sorted(n for n in os.listdir(folder) if n != "SHA256SUMS")
            self.assertEqual(names, expected)
            self.assertEqual(run_quiet(["sha256sum", "-c", "SHA256SUMS"], cwd=folder), 0)

    def test_generated_outputs_carry_references_and_caveat(self):
        files, day, summ = fs.generate_outputs(fs.test_seeds(4))
        for name in ("RESULTS.md", "README.md"):
            self.assertIn(fs.CAVEAT, files[name])
            self.assertIn("concentration-reference accuracy", files[name])
            self.assertIn("persistence-reference accuracy", files[name])
        self.assertIn(fs.CAVEAT, day)
        self.assertIn("Implementation complete, not self-verified.", files["README.md"])
        res = json.loads(files["results.json"])
        self.assertEqual(res["h1"]["h1_outcome"], summ["outcome"])
        self.assertEqual(res["h1"]["caveat"], fs.CAVEAT)
        cal = json.loads(files["calibration.json"])
        self.assertTrue(cal["refit_matches_frozen"])
        self.assertTrue(cal["pooled"]["reference_accuracies_in_sample"])
        for b in cal["batches"]:
            self.assertIn(fs.CAVEAT, b["line"])
        aud = json.loads(files["audit.json"])
        self.assertFalse(aud["pooled"]["reference_accuracies_in_sample"])
        self.assertEqual(len(aud["batches"]), 40)


if __name__ == "__main__":
    unittest.main()
