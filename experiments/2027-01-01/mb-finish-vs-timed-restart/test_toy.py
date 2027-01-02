import contextlib
import copy
import hashlib
import io
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import model as m
import run as r
import finalize as f
import commit_order_check as c

FAKE = "a" * 40
REMOTE = FAKE + "\trefs/heads/2027-01-01/mb-finish-vs-timed-restart\n"
OTHER = "| other-experiment | none | another result |"

CACHE = {}
PATCHES = []
ORIGINAL_STREAM = m.stream


def guarded_stream(seed):
    if m.is_locked(seed):
        raise AssertionError("unit tests must not simulate locked seeds")
    return ORIGINAL_STREAM(seed)


def setUpModule():
    patcher = mock.patch.object(m, "stream", guarded_stream)
    patcher.start()
    PATCHES.append(patcher)
    CACHE["priors"] = {g: r.prior(g) for g in ("calibration", "audit")}
    CACHE["batches"] = {}
    for i in range(50):
        episodes = m.run_batch(m.derive_seeds("test", i))
        verdict = m.summarize(episodes)["verdict"]
        if verdict not in CACHE["batches"]:
            CACHE["batches"][verdict] = i
        if len(CACHE["batches"]) == 2:
            break


def tearDownModule():
    for patcher in PATCHES:
        patcher.stop()
    PATCHES.clear()


def rebuild_for(verdict):
    index = CACHE["batches"][verdict]

    def rebuild(commit1, remote):
        return r.render(
            m.run_batch(m.derive_seeds("test", index)),
            commit1,
            remote,
            CACHE["priors"],
            seed_source="test",
        )
    return rebuild


def write_output(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in data.items():
        (folder / name).write_bytes(content)


class ModelTests(unittest.TestCase):
    def test_manual_sequences(self):
        cases = m.manual_cases()
        self.assertGreaterEqual(len(cases), 5)
        for name, sequence, expected in cases:
            for arm in m.ARMS:
                with self.subTest(name=name, arm=arm):
                    result = m.simulate(arm, tuple(sequence))
                    self.assertEqual((result["success"], result["time_used"]), expected[arm])

    def test_draw_order(self):
        calls = []

        class Recorder:
            def randrange(self, n):
                calls.append(("randrange", n))
                if n == 5:
                    return 0 if len(calls) == 1 else 4
                return 19

            def randint(self, a, b):
                calls.append(("randint", a, b))
                return a

        seed = m.derive_seeds("test")[0]
        with mock.patch.object(m, "stream", lambda value: Recorder()):
            attempts = m.draw_attempts(seed)
        self.assertEqual(len(attempts), 8)
        self.assertEqual(calls[:3], [("randrange", 5), ("randint", 4, 6), ("randrange", 20)])
        for k in range(1, 8):
            self.assertEqual(calls[3*k:3*k+3], [("randrange", 5), ("randint", 1, 3), ("randrange", 20)])
        self.assertEqual(attempts[0], (True, 4, False))
        self.assertEqual(attempts[1], (False, 1, False))

    def test_generation_matches_specification(self):
        seed = m.derive_seeds("test")[1]
        value = int.from_bytes(hashlib.sha256(f"{m.LABEL}:attempts:{seed}".encode()).digest(), "big")
        rng = random.Random(value)
        expected = []
        for _ in range(8):
            slow = rng.randrange(5) < 2
            duration = rng.randint(4, 6) if slow else rng.randint(1, 3)
            draw = rng.randrange(20)
            expected.append((slow, duration, draw < (11 if slow else 5)))
        self.assertEqual(m.draw_attempts(seed), tuple(expected))

    def test_budget_boundaries(self):
        exhausted = m.simulate("finish", (m.slow_ok(4),), budget=3)
        self.assertEqual(exhausted["success"], 0)
        self.assertEqual(exhausted["time_used"], 3)
        self.assertEqual(exhausted["trace"][0]["event"], "budget_exhausted")
        exact = m.simulate("finish", (m.slow_ok(4),), budget=4)
        self.assertEqual((exact["success"], exact["time_used"]), (1, 4))
        single = m.simulate("single_attempt", (m.slow_ok(6),), budget=5)
        self.assertEqual((single["success"], single["time_used"]), (0, 5))
        abandoned = m.simulate("timed_restart", (m.slow_ok(4),), budget=1)
        self.assertEqual((abandoned["success"], abandoned["time_used"]), (0, 1))
        self.assertEqual(abandoned["trace"][0]["event"], "abandoned")
        boundary = m.simulate("timed_restart", (m.fast_ok(2),), budget=2)
        self.assertEqual((boundary["success"], boundary["time_used"]), (1, 2))
        cut = m.simulate("timed_restart", (m.fast_ok(3), m.fast_ok(1)), budget=8)
        self.assertEqual([s["event"] for s in cut["trace"]], ["abandoned", "success"])

    def test_seed_groups_are_separate(self):
        groups = {
            "calibration": [s for i in range(40) for s in m.derive_seeds("calibration", i)],
            "audit": [s for i in range(40) for s in m.derive_seeds("audit", i)],
            "test": [s for i in range(50) for s in m.derive_seeds("test", i)],
        }
        combined = []
        locked_low = m.OFFSETS["locked"]
        locked_high = locked_low + 10_000_000
        for name, seeds in groups.items():
            low = m.OFFSETS[name]
            self.assertTrue(all(low <= s < low + 10_000_000 for s in seeds))
            self.assertTrue(all(s > 10**9 and not 6000 <= s <= 6079 for s in seeds))
            self.assertFalse(any(locked_low <= s < locked_high for s in seeds))
            combined.extend(seeds)
        self.assertEqual(len(combined), len(set(combined)))
        offsets = sorted(m.OFFSETS.values())
        self.assertTrue(all(b - a >= 10_000_000 for a, b in zip(offsets, offsets[1:])))
        self.assertGreater(locked_low, 10**9)

    def test_locked_generation_is_blocked_in_tests(self):
        seed = m.OFFSETS["locked"]
        with self.assertRaises(ValueError):
            m.draw_attempts(seed)
        with self.assertRaises(AssertionError):
            m.draw_attempts(seed, locked_run=True)

    def test_exact_statistics(self):
        def make(finish_wins, losses):
            episodes = []
            for i in range(80):
                a = int(i < finish_wins)
                b = int(finish_wins <= i < finish_wins + losses)
                episodes.append({"arms": {
                    "finish": {"success": a},
                    "timed_restart": {"success": b},
                    "single_attempt": {"success": 0},
                }})
            return m.summarize(episodes)

        one = make(40, 0)
        self.assertEqual(one["mean_difference"], "1/2")
        self.assertEqual(one["difference_sample_variance"], str(Fraction(20, 79)))
        self.assertEqual(one["mean_difference_variance"], str(Fraction(20, 79 * 80)))
        self.assertEqual(one["se"], format(math.sqrt(float(Fraction(20, 79 * 80))), ".6f"))
        self.assertEqual((one["finish_wins"], one["ties"], one["finish_losses"]), (40, 40, 0))
        self.assertEqual(one["verdict"], "HELD")
        self.assertEqual(make(5, 5)["verdict"], "FAILED")
        self.assertEqual(make(4, 5)["verdict"], "FAILED")

    def test_sanity_detects_corrupted_traces(self):
        episodes = m.run_batch(m.derive_seeds("test"))
        good = r.sanity(episodes)
        self.assertTrue(all(x["status"] == "OK" for x in good["checks"]), good)

        changed = copy.deepcopy(episodes)
        changed[0]["arms"]["finish"]["time_used"] = 9
        changed[0]["arms"]["finish"]["trace"][0]["input"] = [False, 99, False]
        bad = {x["name"]: x["status"] for x in r.sanity(changed)["checks"]}
        self.assertEqual(bad["deterministic replay"], "FAILED")
        self.assertEqual(bad["total time used never exceeds 8 in any arm"], "FAILED")
        self.assertEqual(bad["both arms read the same attempt sequence"], "FAILED")

        changed = copy.deepcopy(episodes)
        found = False
        for e in changed:
            trace = e["arms"]["timed_restart"]["trace"]
            for step in trace:
                if step["event"] == "abandoned":
                    step["event"] = "success"
                    e["arms"]["timed_restart"]["success"] = 1
                    found = True
                    break
            if found:
                trace_index = next(i for i, s in enumerate(trace) if s["event"] == "success")
                del trace[trace_index + 1:]
                break
        self.assertTrue(found)
        bad = {x["name"]: x["status"] for x in r.sanity(changed)["checks"]}
        self.assertEqual(bad["an abandoned attempt never succeeds"], "FAILED")

        original = m.simulate
        calls = {"finish": 0}

        def changing(arm, attempts, budget=m.BUDGET):
            result = original(arm, attempts, budget)
            if arm == "finish":
                calls["finish"] += 1
                if calls["finish"] % 3 == 0:
                    result["success"] = 1 - result["success"]
            return result

        with mock.patch.object(m, "simulate", changing):
            bad = {x["name"]: x["status"] for x in r.sanity(episodes)["checks"]}
        self.assertEqual(bad["two copies of finish differ by exactly zero"], "FAILED")

        cases = m.manual_cases()
        name, sequence, expected = cases[0]
        wrong = copy.deepcopy(expected)
        wrong["finish"] = (0, 0)
        with mock.patch.object(m, "manual_cases", lambda: [(name, sequence, wrong)]):
            bad = {x["name"]: x["status"] for x in r.sanity(episodes)["checks"]}
        self.assertEqual(bad["manual sequences give the expected outcome in each arm"], "FAILED")

    def test_preregistered_prior_values(self):
        lines = (HERE / "PREREG.md").read_text(encoding="utf-8").splitlines()
        for group in ("calibration", "audit"):
            for line in r.prior_lines(CACHE["priors"][group]):
                self.assertIn(line, lines)
        self.assertIn(r.DISCLOSURE, "\n".join(lines))
        self.assertEqual(m.digest((HERE / "PREREG.md").read_bytes()), c.PREREG_SHA256)


class TempCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.day = self.tmp / "repo" / "experiments" / "2027-01-01"
        self.tool = self.day / r.EXPERIMENT
        self.tool.mkdir(parents=True)
        for name in r.BASE_FILES:
            (self.tool / name).write_bytes((HERE / name).read_bytes())
        self.remote = self.tmp / "remote.txt"
        self.remote.write_text(REMOTE, encoding="utf-8")

    def cli(self, args, builder=None):
        err = io.StringIO()
        replacement = builder or mock.Mock(side_effect=AssertionError("evaluation must not start"))
        with mock.patch.object(r, "HERE", self.tool), mock.patch.object(r, "build_locked", replacement):
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                try:
                    code = r.main(args)
                except SystemExit as exc:
                    code = exc.code
        return code


class CliTests(TempCase):
    def args(self, out):
        values = ["--commit1", FAKE, "--ls-remote-file", str(self.remote)]
        if out is not None:
            values += ["--out", str(out)]
        return values

    def test_denied_output_paths(self):
        nonempty = self.tmp / "nonempty"
        nonempty.mkdir()
        (nonempty / "x").write_text("x")
        existing = self.tmp / "file"
        existing.write_text("x")
        target = self.tmp / "target"
        target.mkdir()
        link = self.tmp / "link"
        link.symlink_to(target, target_is_directory=True)
        dangling = self.tmp / "dangling"
        dangling.symlink_to(self.tmp / "absent")

        denied = [
            None, "", self.tool, self.tool / "new", self.day, self.day.parent,
            self.tmp, nonempty, existing, link, link / "new", dangling,
            str(self.tmp / "target" / ".." / "new"),
        ]
        for out in denied:
            with self.subTest(out=str(out)):
                builder = mock.Mock(side_effect=AssertionError("evaluation must not start"))
                self.assertEqual(self.cli(self.args(out), builder), 2)
                builder.assert_not_called()
        self.assertFalse((target / "new").exists())

    def test_relative_symlink_output_is_denied(self):
        target = self.tmp / "target"
        target.mkdir()
        (self.tmp / "link").symlink_to(target, target_is_directory=True)
        previous = os.getcwd()
        try:
            os.chdir(self.tmp)
            self.assertEqual(self.cli(self.args("link/new")), 2)
        finally:
            os.chdir(previous)

    def test_denied_evidence(self):
        bad = [
            "",
            FAKE + " refs/heads/main\n",
            "b" * 40 + "\trefs/heads/main\n",
            FAKE + "\trefs/tags/main\n",
            FAKE + "\trefs/heads/\n",
            REMOTE + REMOTE,
            REMOTE + "\n",
            REMOTE.replace("\n", "\r\n"),
            "\n" + REMOTE,
        ]
        for i, value in enumerate(bad):
            with self.subTest(i=i):
                self.remote.write_bytes(value.encode())
                out = self.tmp / f"result-{i}"
                self.assertEqual(self.cli(self.args(out)), 2)
                self.assertFalse(out.exists())
        self.remote.write_text(REMOTE)
        for sha in ("a" * 39, "g" * 40):
            self.assertEqual(self.cli(["--out", str(self.tmp / "new"), "--commit1", sha,
                                       "--ls-remote-file", str(self.remote)]), 2)
        self.assertEqual(self.cli(["--out", str(self.tmp / "new"), "--commit1", FAKE]), 2)
        self.assertEqual(self.cli(["--out", str(self.tmp / "new"), "--ls-remote-file", str(self.remote)]), 2)
        self.assertEqual(self.cli(["--out", str(self.tmp / "new"), "--commit1", FAKE,
                                   "--ls-remote-file", str(self.tmp / "missing")]), 2)

    def test_subprocess_denies_missing_output(self):
        process = subprocess.run(
            [sys.executable, "-I", "-B", str(HERE / "run.py"),
             "--commit1", FAKE, "--ls-remote-file", str(self.remote)],
            capture_output=True, text=True,
        )
        self.assertEqual(process.returncode, 2)

    def test_cli_writes_output_through_test_builder(self):
        out = self.tmp / "new"
        builder = mock.Mock(side_effect=rebuild_for("HELD"))
        self.assertEqual(self.cli(self.args(out), builder), 0)
        builder.assert_called_once_with(FAKE, REMOTE)
        self.assertEqual(set(p.name for p in out.iterdir()), set(r.GENERATED))
        empty = self.tmp / "empty"
        empty.mkdir()
        self.assertEqual(self.cli(self.args(empty), mock.Mock(side_effect=rebuild_for("FAILED"))), 0)
        self.assertEqual(json.loads((empty / "results.json").read_text())["H1"]["verdict"], "FAILED")

    def test_cli_uses_locked_seed_list(self):
        fake_locked = m.derive_seeds("test")
        with mock.patch.object(m, "locked_seeds", return_value=fake_locked) as selected:
            with mock.patch.object(r, "prior", side_effect=lambda g: CACHE["priors"][g]):
                with mock.patch.object(r, "render", return_value={}) as rendered:
                    r.build_locked(FAKE, REMOTE)
        selected.assert_called_once_with()
        episodes = rendered.call_args.args[0]
        self.assertEqual([e["seed"] for e in episodes], list(fake_locked))


def json_reference_problems(value):
    problems = []
    if isinstance(value, dict):
        direct = list(value.keys()) + [v for v in value.values() if isinstance(v, str)]
        if any("H1" in item for item in direct):
            if "single_attempt_reference" not in value or value.get("caveat") != r.CAVEAT:
                problems.append(value)
        for child in value.values():
            problems.extend(json_reference_problems(child))
    elif isinstance(value, list):
        for child in value:
            problems.extend(json_reference_problems(child))
    return problems


class WorkflowTests(TempCase):
    def prepare(self, verdict="HELD", existing=False):
        self.rebuild = rebuild_for(verdict)
        data = self.rebuild(FAKE, REMOTE)
        source = self.tmp / "source"
        write_output(source, data)
        if existing:
            (self.day / "README.md").write_text(f.update_day(None, OTHER), encoding="utf-8")
        f.install(source, self.tool, expected=data)
        return data

    def test_commit_one_and_partial_state(self):
        self.assertEqual(c.check(self.tool, self.fail)[0], 3)
        (self.tool / "results.json").write_text("{}")
        self.assertEqual(c.check(self.tool, self.fail)[0], 1)
        (self.tool / "results.json").unlink()
        with open(self.tool / "PREREG.md", "ab") as handle:
            handle.write(b"\n")
        self.assertEqual(c.check(self.tool, self.fail)[0], 1)

    def test_completed_held_and_failed(self):
        for index, verdict in enumerate(("HELD", "FAILED")):
            with self.subTest(verdict=verdict):
                if index:
                    for name in ["SHA256SUMS"] + list(r.GENERATED):
                        (self.tool / name).unlink()
                    (self.day / "README.md").unlink()
                data = self.prepare(verdict) if index == 0 else self.install_again(verdict)
                result = json.loads(data["results.json"])
                self.assertEqual(result["H1"]["verdict"], verdict)
                self.assertEqual(result["commit1"], FAKE)
                self.assertEqual(result["ls_remote"], REMOTE)
                self.assertIn(REMOTE, data["RESULTS.md"].decode())
                self.assertIn(FAKE, data["RESULTS.md"].decode())
                self.assertIn("## Harness limits", data["RESULTS.md"].decode())
                self.assertEqual(c.check(self.tool, self.rebuild), (0, "commit-2 state: outputs, checksums and day README match"))
                row = data["day-row.md"].decode().rstrip("\n")
                self.assertEqual(
                    (self.day / "README.md").read_text(encoding="utf-8"),
                    "# experiments/2027-01-01\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n"
                    + row + "\n\nDo not merge experiment PRs without Ork review.\n",
                )
                for name, content in data.items():
                    text = content.decode()
                    if name.endswith(".json"):
                        self.assertEqual(json_reference_problems(json.loads(text)), [], name)
                    else:
                        for line in text.splitlines():
                            if "H1" in line:
                                self.assertIn("single_attempt", line, name)
                                self.assertIn(r.CAVEAT, line, name)
                manifest = (self.tool / "SHA256SUMS").read_text().splitlines()
                names = [line.split("  ", 1)[1] for line in manifest]
                self.assertEqual(sorted(names), sorted(list(r.BASE_FILES) + list(r.GENERATED)))
                readme = data["README.md"].decode()
                self.assertIn(r.DISCLOSURE, readme)
                self.assertIn(r.PAPER, readme)
                self.assertTrue(readme.endswith("Implementation complete, not self-verified.\n"))

    def install_again(self, verdict):
        self.rebuild = rebuild_for(verdict)
        data = self.rebuild(FAKE, REMOTE)
        source = self.tmp / "source"
        write_output(source, data)
        f.install(source, self.tool, expected=data)
        return data

    def test_existing_day_readme_and_later_row(self):
        data = self.prepare(existing=True)
        row = data["day-row.md"].decode().rstrip("\n")
        day = self.day / "README.md"
        text = day.read_text()
        self.assertLess(text.index(OTHER), text.index(row))
        later = "| later-experiment | none | later result |"
        day.write_text(text.replace(row + "\n", row + "\n" + later + "\n"))
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 0)
        with self.assertRaises(r.Denial):
            f.update_day(day.read_text(), row)

    def test_changed_outputs_are_detected(self):
        data = self.prepare()
        path = self.tool / "RESULTS.md"
        path.write_bytes(data["RESULTS.md"] + b"changed\n")
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 1)
        (self.tool / "SHA256SUMS").write_bytes(f.sums_bytes(self.tool))
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 1)
        path.write_bytes(data["RESULTS.md"])
        manifest = f.sums_bytes(self.tool)
        (self.tool / "SHA256SUMS").write_bytes(manifest + b"0" * 64 + b"  ../README.md\n")
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 1)
        (self.tool / "SHA256SUMS").write_bytes(manifest)
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 0)

        result = json.loads(data["results.json"])
        result["commit1"] = "b" * 40
        result["ls_remote"] = REMOTE.replace(FAKE, "b" * 40)
        (self.tool / "results.json").write_text(r.json_text(result))
        (self.tool / "SHA256SUMS").write_bytes(f.sums_bytes(self.tool))
        received = []

        def tracking(commit1, remote):
            received.append((commit1, remote))
            return self.rebuild(commit1, remote)

        self.assertEqual(c.check(self.tool, tracking)[0], 1)
        self.assertEqual(received, [("b" * 40, result["ls_remote"])])

    def test_invalid_day_readme_is_detected(self):
        data = self.prepare()
        row = data["day-row.md"].decode().rstrip("\n")
        day = self.day / "README.md"
        original = day.read_text()
        variants = [
            original.replace(row + "\n", ""),
            original.replace(row + "\n", row + "\n" + row + "\n"),
            original + "\n" + r.FOOTER + "\n",
            original + r.FOOTER + "\n",
            original + "extra line\n",
            original.replace(r.FOOTER, ""),
            "<" * 7 + " HEAD\n" + original,
            ">" * 7 + " branch\n" + original,
            "=" * 7 + "\n" + original,
        ]
        for text in variants:
            day.write_text(text)
            self.assertEqual(c.check(self.tool, self.rebuild)[0], 1)
        day.write_text(original)
        self.assertEqual(c.check(self.tool, self.rebuild)[0], 0)

    def test_evidence_without_final_newline(self):
        remote = REMOTE.rstrip("\n")
        data = rebuild_for("HELD")(FAKE, remote)
        self.assertEqual(json.loads(data["results.json"])["ls_remote"], remote)
        self.assertIn(remote + "\n", data["RESULTS.md"].decode())

    def test_current_folder_state(self):
        present = [name for name in r.GENERATED if (HERE / name).exists()]
        if not present:
            self.assertEqual(c.check(HERE, self.fail)[0], 3)
        else:
            self.assertEqual(set(present), set(r.GENERATED))
            self.assertEqual((HERE / "SHA256SUMS").read_bytes(), f.sums_bytes(HERE))


if __name__ == "__main__":
    unittest.main()
