"""Tests for cert_gate (stdlib unittest). Run: python3 -B -m unittest test_cert_gate

w40 fold: WorldAfterTrap (#171 L1), SplitSweep (#171 I1), ArmReasons (#171 I2).
"""

import contextlib
import copy
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import cert_gate
import mutants
from cert_gate import Deny

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
BAD = os.path.join(FIX, "bad")
MISMATCH = os.path.join(FIX, "mismatch")
STDERR_RE = re.compile(r"^DENY [a-z_]+: \S")

DECLARED = {
    "fresh": ("PASS", "PASS", "fresh"),
    "stale_in_certified": ("PASS", "FAIL", "stale_misses_new_risk"),
    "still_valid_outside": ("PASS", "PASS", "still_valid_outside"),
    "repaired": ("PASS", "PASS", "repaired"),
}

BAD_CODES = {
    "bad_bom": "bad_bom",
    "bad_cr": "bad_cr",
    "bad_declared_class": "bad_declared",
    "bad_declared_value": "bad_declared",
    "bad_encoding": "bad_encoding",
    "bad_json": "bad_json",
    "bad_pins_line": "bad_pins",
    "case_id_bad": "bad_id",
    "cell_not_string": "bad_type",
    "cert_already_unsafe": "cert_already_unsafe",
    "digest_field": "bad_field",
    "duplicate_case_id": "duplicate_id",
    "duplicate_cell": "duplicate_cell",
    "duplicate_declared_row": "duplicate_id",
    "duplicate_key": "duplicate_key",
    "duplicate_world_id": "duplicate_id",
    "empty_cert": "empty_cert",
    "empty_world_after": "empty_world_after",
    "extra_field": "bad_field",
    "follows_cycle": "bad_world",
    "missing_file": "missing_file",
    "missing_world_after": "missing_world_after",
    "nan_constant": "bad_json",
    "no_pins": "unpinned",
    "null_world_after": "missing_world_after",
    "pin_mismatch": "pin_mismatch",
    "pin_missing": "unpinned",
    "safe_not_list": "bad_type",
    "size_mismatch": "pin_mismatch",
    "too_deep": "too_deep",
    "too_many_cases": "too_many",
    "too_many_cells": "too_many",
    "unknown_cell": "unknown_cell",
    "unknown_cell_in_world": "unknown_cell",
    "unknown_follows": "unknown_world",
    "unknown_world": "unknown_world",
    "unknown_world_after": "unknown_world",
    "world_no_unsafe": "bad_world",
    "world_order": "world_order",
}

CELLS = ["c00", "c01", "c02", "c10", "c11", "c12", "c20", "c21", "c22"]
TOP = ["c00", "c01", "c02", "c10", "c11", "c12"]
BASE_WORLDS = {"cells": CELLS, "worlds": [{"id": "w0", "follows": None, "unsafe": ["c22"]}]}


def run_main(args):
    """The CLI in-process, so a mutated module is the one exercised."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cert_gate.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def run_cli(args, script="cert_gate.py"):
    return subprocess.run([sys.executable, "-B", os.path.join(HERE, script)] + list(args),
                          capture_output=True, text=True, cwd=HERE, timeout=60)


def deny_code(fn, *args):
    try:
        fn(*args)
    except Deny as exc:
        return exc.code
    return None


def valid_rows():
    worlds, cases, _ = cert_gate.load_case(VALID)
    return {r["case"]: r for r in cert_gate.evaluate(worlds, cases)}


def write_case(root, worlds, cases, declared, raw=None):
    blobs = {"worlds.json": json.dumps(worlds).encode(),
             "cases.json": json.dumps(cases).encode(),
             "declared.json": json.dumps(declared).encode()}
    blobs.update(raw or {})
    for name, data in blobs.items():
        with open(os.path.join(root, name), "wb") as fh:
            fh.write(data)
    with open(os.path.join(root, "pins.txt"), "wb") as fh:
        for name in sorted(blobs):
            fh.write(("%s  %d  %s\n" % (hashlib.sha256(blobs[name]).hexdigest(),
                                         len(blobs[name]), name)).encode())


def one_case(cid="k00", issued="w0", after="w0", safe=None):
    return {"id": cid, "cert": {"issued_against": issued, "safe": list(TOP if safe is None else safe)},
            "world_after": after}


ONE_DECLARED = {"declared": [{"case": "k00", "arm_a": "PASS", "arm_b": "PASS", "class": "fresh"}]}


def load_tmp(worlds, cases, declared=None, raw=None):
    with tempfile.TemporaryDirectory() as root:
        write_case(root, worlds, cases, ONE_DECLARED if declared is None else declared, raw)
        return cert_gate.load_case(root)


def load_tmp_code(worlds, cases, declared=None, raw=None):
    try:
        load_tmp(worlds, cases, declared, raw)
    except Deny as exc:
        return exc.code
    return None


class PlantedCases(unittest.TestCase):
    """The four declared rows and the gate over them."""

    def test_planted_rows_match_declared_table(self):
        rows = valid_rows()
        self.assertEqual(sorted(rows), sorted(DECLARED))
        for cid, want in DECLARED.items():
            with self.subTest(cid=cid):
                r = rows[cid]
                self.assertEqual((r["arm_a"], r["arm_b"], r["class"]), want)

    def test_planted_stale_in_certified_fails_arm_b_only(self):
        r = valid_rows()["stale_in_certified"]
        self.assertEqual((r["arm_a"], r["arm_b"], r["arm_b_reason"]), ("PASS", "FAIL", "stale_misses_new_risk"))
        self.assertEqual(r["new_risk_inside"], ["c11"])

    def test_planted_still_valid_outside_and_repaired_pass_arm_b(self):
        rows = valid_rows()
        for cid in ("still_valid_outside", "repaired", "fresh"):
            with self.subTest(cid=cid):
                self.assertEqual((rows[cid]["arm_b"], rows[cid]["arm_b_reason"]), ("PASS", "ok"))
                self.assertEqual(rows[cid]["new_risk_inside"], [])

    def test_valid_gate_exits_0_in_process(self):
        rc, out, err = run_main(["--case", VALID])
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("- gate: PASS\n", out)
        self.assertNotIn("differs", out)

    def test_declared_fixture_equals_rubric_table(self):
        _, _, declared = cert_gate.load_case(VALID)
        self.assertEqual(declared, DECLARED)


class ReadTrace(unittest.TestCase):
    """Arm A reads only the certificate's issue world (L1)."""

    def test_arm_a_reads_only_issue_world(self):
        for cid, r in valid_rows().items():
            with self.subTest(cid=cid):
                self.assertEqual(r["arm_a_reads"], [r["issued_against"]])
                if r["world_after"] != r["issued_against"]:
                    self.assertNotIn(r["world_after"], r["arm_a_reads"])

    def test_arm_b_reads_issue_world_then_world_after(self):
        for cid, r in valid_rows().items():
            with self.subTest(cid=cid):
                self.assertEqual(r["arm_b_reads"], [r["issued_against"], r["world_after"]])

    def test_arm_a_verdict_ignores_world_after(self):
        worlds, cases, _ = cert_gate.load_case(VALID)
        for case in cases:
            for wid in sorted(worlds):
                moved = dict(case, world_after=wid)
                with self.subTest(case=case["id"], world_after=wid):
                    view = cert_gate.WorldView(worlds)
                    self.assertEqual(cert_gate.arm_a(moved, view), ("PASS", "ok"))
                    self.assertEqual(view.reads, [case["cert"]["issued_against"]])


class WorldAfterRead(Exception):
    """Raised by TrapWorlds when the forbidden world is read."""


class TrapWorlds(dict):
    """A world table that raises on any read of one forbidden world id.

    Covers `get`, `__getitem__` and the bulk views of the raw dict, so a read
    that bypasses WorldView's log still trips it.
    """

    def __init__(self, worlds, forbidden):
        super().__init__(worlds)
        self.forbidden = forbidden
        self.hits = []

    def _check(self, key):
        if key == self.forbidden:
            self.hits.append(key)
            raise WorldAfterRead(key)

    def __getitem__(self, key):
        self._check(key)
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        self._check(key)
        return dict.get(self, key, default)

    def values(self):
        self.hits.append("values")
        raise WorldAfterRead("values")

    def items(self):
        self.hits.append("items")
        raise WorldAfterRead("items")


class WorldAfterTrap(unittest.TestCase):
    """#171 L1: arm A never reads world_after, not even through the raw table."""

    def moved_cases(self):
        worlds, cases, _ = cert_gate.load_case(VALID)
        for case in cases:
            for wid in sorted(worlds):
                if wid != case["cert"]["issued_against"]:
                    yield worlds, dict(case, world_after=wid)

    def test_arm_a_passes_under_world_after_trap(self):
        seen = 0
        for worlds, moved in self.moved_cases():
            trap = TrapWorlds(worlds, moved["world_after"])
            view = cert_gate.WorldView(trap)
            with self.subTest(case=moved["id"], world_after=moved["world_after"]):
                try:
                    got = cert_gate.arm_a(moved, view)
                except WorldAfterRead as exc:
                    self.fail("arm A read world_after %s" % exc)
                self.assertEqual(got, ("PASS", "ok"))
                self.assertEqual(trap.hits, [])
                self.assertEqual(view.reads, [moved["cert"]["issued_against"]])
            seen += 1
        self.assertEqual(seen, 8)

    def test_trap_fires_on_arm_b(self):
        for worlds, moved in self.moved_cases():
            trap = TrapWorlds(worlds, moved["world_after"])
            with self.subTest(case=moved["id"], world_after=moved["world_after"]):
                with self.assertRaises(WorldAfterRead):
                    cert_gate.arm_b(moved, cert_gate.WorldView(trap))
                self.assertEqual(trap.hits, [moved["world_after"]])

    def test_trap_fires_on_raw_reads(self):
        worlds, _, _ = cert_gate.load_case(VALID)
        trap = TrapWorlds(worlds, "w1_in")
        for read in (lambda: trap["w1_in"], lambda: trap.get("w1_in"), lambda: list(trap.values()),
                     lambda: list(trap.items())):
            with self.assertRaises(WorldAfterRead):
                read()
        self.assertEqual(trap["w0"]["id"], "w0")


SWEEP_OTHERS = [c for c in CELLS if c != "c22"]


def sweep_cases():
    """Every set of new obstacles over w0 (2**8 worlds), one TOP certificate each."""
    worlds_obj = {"cells": CELLS, "worlds": [{"id": "w0", "follows": None, "unsafe": ["c22"]}]}
    picks = []
    for mask in range(1 << len(SWEEP_OTHERS)):
        new = [c for i, c in enumerate(SWEEP_OTHERS) if mask >> i & 1]
        picks.append(new)
    out = []
    for start in range(0, len(picks), 15):
        chunk = picks[start:start + 15]
        w = copy.deepcopy(worlds_obj)
        cases = []
        for j, new in enumerate(chunk):
            wid = "w%03d" % (start + j)
            w["worlds"].append({"id": wid, "follows": "w0", "unsafe": sorted(["c22"] + new)})
            if new:
                cases.append(one_case("k%03d" % (start + j), after=wid))
        cell_set, worlds = cert_gate.parse_worlds(w)
        parsed = cert_gate.parse_cases({"cases": cases}, cell_set, worlds) if cases else []
        for case, new in zip(parsed, [n for n in chunk if n]):
            out.append((worlds, case, new))
    return out


class SplitSweep(unittest.TestCase):
    """#171 I1: arm B and classify() checked apart against a reference written here."""

    def test_sweep_arm_b_and_class_match_reference(self):
        rows = sweep_cases()
        self.assertEqual(len(rows), 255)
        stale = 0
        for worlds, case, new in rows:
            hit = [c for c in TOP if c in new]
            want_b = "FAIL" if hit else "PASS"
            want_k = "stale_misses_new_risk" if hit else "still_valid_outside"
            with self.subTest(case=case["id"]):
                b, reason = cert_gate.arm_b(case, cert_gate.WorldView(worlds))
                self.assertEqual(b, want_b)
                self.assertEqual(reason, "stale_misses_new_risk" if hit else "ok")
                self.assertEqual(cert_gate.classify(case, worlds), want_k)
                self.assertEqual(cert_gate.new_risk_inside(case, worlds), sorted(hit))
            stale += 1 if hit else 0
        self.assertEqual(stale, 255 - 3)


class ArmReasons(unittest.TestCase):
    """#171 I2: cert_already_unsafe is a loader DENY, never an arm reason."""

    def test_arm_reasons_are_only_ok_or_stale(self):
        reasons = set()
        for r in valid_rows().values():
            reasons.update((r["arm_a_reason"], r["arm_b_reason"]))
        for worlds, case, _ in sweep_cases():
            reasons.add(cert_gate.arm_a(case, cert_gate.WorldView(worlds))[1])
            reasons.add(cert_gate.arm_b(case, cert_gate.WorldView(worlds))[1])
        self.assertEqual(reasons, {"ok", "stale_misses_new_risk"})

    def test_loader_deny_cli_shape(self):
        rc, out, err = run_main(["--case", os.path.join(BAD, "cert_already_unsafe")])
        self.assertEqual((rc, out), (2, ""))
        self.assertEqual(len(err.splitlines()), 1)
        self.assertTrue(err.startswith("DENY cert_already_unsafe: "), err)


class FreshnessRule(unittest.TestCase):
    """Arm B fails exactly when a new obstacle lands inside the certificate."""

    def worlds_with_new(self, cell):
        w = copy.deepcopy(BASE_WORLDS)
        w["worlds"].append({"id": "w1", "follows": "w0", "unsafe": sorted(["c22", cell])})
        return w

    def test_each_single_new_obstacle(self):
        for cell in CELLS:
            if cell == "c22":
                continue
            worlds, cases, _ = load_tmp(self.worlds_with_new(cell), {"cases": [one_case(after="w1")]})
            row = cert_gate.evaluate(worlds, cases)[0]
            with self.subTest(cell=cell):
                if cell in TOP:
                    self.assertEqual((row["arm_a"], row["arm_b"], row["class"]),
                                     ("PASS", "FAIL", "stale_misses_new_risk"))
                else:
                    self.assertEqual((row["arm_a"], row["arm_b"], row["class"]),
                                     ("PASS", "PASS", "still_valid_outside"))

    def test_many_outside_changes_still_pass(self):
        w = copy.deepcopy(BASE_WORLDS)
        w["worlds"].append({"id": "w1", "follows": "w0", "unsafe": ["c20", "c21", "c22"]})
        w["worlds"].append({"id": "w2", "follows": "w1", "unsafe": ["c20", "c21"]})
        worlds, cases, _ = load_tmp(w, {"cases": [one_case(after="w1"), one_case("k01", after="w2")]})
        for row in cert_gate.evaluate(worlds, cases):
            with self.subTest(case=row["case"]):
                self.assertEqual((row["arm_b"], row["class"]), ("PASS", "still_valid_outside"))

    def test_two_steps_later_inside_still_fails(self):
        w = copy.deepcopy(BASE_WORLDS)
        w["worlds"].append({"id": "w1", "follows": "w0", "unsafe": ["c20", "c22"]})
        w["worlds"].append({"id": "w2", "follows": "w1", "unsafe": ["c01", "c20", "c22"]})
        worlds, cases, _ = load_tmp(w, {"cases": [one_case(after="w2")]})
        row = cert_gate.evaluate(worlds, cases)[0]
        self.assertEqual((row["arm_a"], row["arm_b"], row["new_risk_inside"]), ("PASS", "FAIL", ["c01"]))

    def test_repaired_cert_passes_and_is_classed_repaired(self):
        w = self.worlds_with_new("c11")
        safe = [c for c in TOP if c != "c11"]
        worlds, cases, _ = load_tmp(w, {"cases": [one_case(issued="w1", after="w1", safe=safe)]})
        row = cert_gate.evaluate(worlds, cases)[0]
        self.assertEqual((row["arm_a"], row["arm_b"], row["class"]), ("PASS", "PASS", "repaired"))

    def test_class_comes_from_fixture_not_arms(self):
        worlds, cases, _ = cert_gate.load_case(VALID)
        got = {c["id"]: cert_gate.classify(c, worlds) for c in cases}
        self.assertEqual(got, {k: v[2] for k, v in DECLARED.items()})


class GateCompare(unittest.TestCase):
    """Row-by-row, three-column compare; counts are not enough (L3)."""

    def test_equal_tables_have_no_diffs(self):
        self.assertEqual(cert_gate.compare_tables(dict(DECLARED), DECLARED), [])

    def test_row_swap_is_caught_though_counts_match(self):
        swapped = dict(DECLARED)
        swapped["stale_in_certified"] = ("PASS", "PASS", "stale_misses_new_risk")
        swapped["still_valid_outside"] = ("PASS", "FAIL", "still_valid_outside")
        self.assertEqual(cert_gate.pass_counts(swapped), cert_gate.pass_counts(DECLARED))
        diffs = cert_gate.compare_tables(swapped, DECLARED)
        self.assertEqual(len(diffs), 2)

    def test_class_only_difference_is_caught(self):
        other = dict(DECLARED)
        other["fresh"] = ("PASS", "PASS", "repaired")
        self.assertEqual(cert_gate.compare_tables(other, DECLARED),
                         ["fresh: observed PASS/PASS/repaired, declared PASS/PASS/fresh"])

    def test_missing_and_extra_ids_are_caught(self):
        fewer = dict(DECLARED)
        del fewer["repaired"]
        self.assertEqual(cert_gate.compare_tables(fewer, DECLARED), ["repaired: declared but not observed"])
        self.assertEqual(cert_gate.compare_tables(DECLARED, fewer), ["repaired: observed but not declared"])

    def test_mismatch_fixtures_exit_1_in_process(self):
        for name in ("row_swap", "class_swap", "missing_row"):
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(MISMATCH, name)])
                self.assertEqual((rc, err), (1, ""))
                self.assertIn("- gate: FAIL\n", out)
                self.assertIn("- differs: ", out)

    def test_row_swap_fixture_has_equal_pass_counts(self):
        _, _, declared = cert_gate.load_case(os.path.join(MISMATCH, "row_swap"))
        self.assertEqual(cert_gate.pass_counts(declared), cert_gate.pass_counts(DECLARED))


class Refusals(unittest.TestCase):
    """Malformed or unpinned input: DENY, exit 2, empty stdout, one stderr line."""

    def test_bad_fixture_list_is_complete(self):
        self.assertEqual(sorted(os.listdir(BAD)), sorted(BAD_CODES))

    def test_every_bad_fixture_denies_in_process(self):
        for name, code in sorted(BAD_CODES.items()):
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(BAD, name)])
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                lines = err.splitlines()
                self.assertEqual(len(lines), 1)
                self.assertRegex(lines[0], STDERR_RE)
                self.assertTrue(lines[0].startswith("DENY %s: " % code), lines[0])

    def test_empty_world_after_is_deny_not_pass(self):
        rc, out, err = run_main(["--case", os.path.join(BAD, "empty_world_after")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY empty_world_after: "))

    def test_missing_world_after_is_deny(self):
        for name in ("missing_world_after", "null_world_after"):
            with self.subTest(name=name):
                self.assertEqual(deny_code(cert_gate.load_case, os.path.join(BAD, name)), "missing_world_after")

    def test_cert_already_unsafe_is_deny(self):
        self.assertEqual(deny_code(cert_gate.load_case, os.path.join(BAD, "cert_already_unsafe")),
                         "cert_already_unsafe")

    def test_unknown_cell_is_deny(self):
        for name in ("unknown_cell", "unknown_cell_in_world"):
            with self.subTest(name=name):
                self.assertEqual(deny_code(cert_gate.load_case, os.path.join(BAD, name)), "unknown_cell")

    def test_pin_hash_mismatch_same_size_is_deny(self):
        path = os.path.join(BAD, "pin_mismatch")
        with open(os.path.join(path, "cases.json"), "rb") as fh:
            size = len(fh.read())
        with open(os.path.join(path, "pins.txt"), "rb") as fh:
            self.assertIn(("  %d  cases.json" % size).encode(), fh.read())
        self.assertEqual(deny_code(cert_gate.load_case, path), "pin_mismatch")

    def test_digest_field_is_refused(self):
        self.assertEqual(deny_code(cert_gate.load_case, os.path.join(BAD, "digest_field")), "bad_field")

    def test_world_after_must_follow_issue_world(self):
        self.assertEqual(deny_code(cert_gate.load_case, os.path.join(BAD, "world_order")), "world_order")

    def test_type_checked_before_lookup(self):
        w = copy.deepcopy(BASE_WORLDS)
        self.assertEqual(load_tmp_code(w, {"cases": {"k00": one_case()}}), "bad_type")
        self.assertEqual(load_tmp_code(w, {"cases": ["k00"]}), "bad_type")
        self.assertEqual(load_tmp_code(w, {"cases": [dict(one_case(), world_after=7)]}), "bad_id")
        bad_safe = one_case()
        bad_safe["cert"]["safe"] = [["c00"]]
        self.assertEqual(load_tmp_code(w, {"cases": [bad_safe]}), "bad_type")
        self.assertEqual(load_tmp_code({"cells": "c00", "worlds": []}, {"cases": [one_case()]}), "bad_type")

    def test_usage_and_missing_case(self):
        self.assertEqual(run_main([])[0], 2)
        self.assertTrue(run_main([])[2].startswith("DENY usage: "))
        rc, out, err = run_main(["--case", os.path.join(FIX, "no-such-case")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_case: "))

    def test_on_expiry_must_be_a_refusal_value(self):
        self.assertEqual(cert_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertIn(cert_gate.ON_EXPIRY, cert_gate.ON_EXPIRY_SET)
        self.assertEqual(cert_gate.ON_EXPIRY_SET, ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD"))
        saved = cert_gate.ON_EXPIRY
        try:
            cert_gate.ON_EXPIRY = "PASS"
            rc, out, err = run_main(["--case", VALID])
        finally:
            cert_gate.ON_EXPIRY = saved
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY bad_config: "))


class Caps(unittest.TestCase):
    """Each cap at the limit and one over."""

    def test_cells_cap(self):
        for n, want in ((64, None), (65, "too_many")):
            w = copy.deepcopy(BASE_WORLDS)
            w["cells"] = CELLS + ["x%02d" % i for i in range(n - len(CELLS))]
            with self.subTest(n=n):
                self.assertEqual(load_tmp_code(w, {"cases": [one_case()]}), want)

    def test_cases_cap(self):
        for n, want in ((32, None), (33, "too_many")):
            cases = {"cases": [one_case("k%02d" % i) for i in range(n)]}
            with self.subTest(n=n):
                self.assertEqual(load_tmp_code(copy.deepcopy(BASE_WORLDS), cases), want)

    def test_worlds_cap(self):
        for n, want in ((16, None), (17, "too_many")):
            w = copy.deepcopy(BASE_WORLDS)
            w["worlds"] += [{"id": "w%02d" % i, "follows": "w0", "unsafe": ["c22"]} for i in range(1, n)]
            with self.subTest(n=n):
                self.assertEqual(load_tmp_code(w, {"cases": [one_case()]}), want)

    def test_declared_rows_cap(self):
        for n, want in ((32, None), (33, "too_many")):
            d = {"declared": [{"case": "k%02d" % i, "arm_a": "PASS", "arm_b": "PASS", "class": "fresh"}
                              for i in range(n)]}
            with self.subTest(n=n):
                self.assertEqual(load_tmp_code(copy.deepcopy(BASE_WORLDS), {"cases": [one_case()]}, d), want)

    def test_depth_cap(self):
        self.assertEqual(cert_gate.json_depth("[" * 8 + "]" * 8), 8)
        self.assertEqual(deny_code(cert_gate.json_depth, "[" * 9 + "]" * 9), "too_deep")
        self.assertEqual(deny_code(cert_gate.parse_json_bytes, b"[" * 200000, "x.json"), "too_deep")
        self.assertEqual(cert_gate.json_depth('["[[[[[[[[[[[["]'), 1)

    def test_depth_cap_through_load(self):
        nested = {"cases": [one_case()]}
        for depth, want in ((8, None), (9, "too_deep")):
            extra = (b"[" * (depth - 1)) + (b"]" * (depth - 1))
            raw = json.dumps(nested).encode()[:-1] + b", \"pad\": " + extra + b"}"
            with self.subTest(depth=depth):
                code = load_tmp_code(copy.deepcopy(BASE_WORLDS), nested, raw={"cases.json": raw})
                self.assertEqual(code, "bad_field" if want is None else want)

    def test_file_size_cap(self):
        body = json.dumps({"cases": [one_case()]}).encode()
        for size, want in ((65536, None), (65537, "too_large")):
            raw = body + b" " * (size - len(body))
            self.assertEqual(len(raw), size)
            with self.subTest(size=size):
                self.assertEqual(load_tmp_code(copy.deepcopy(BASE_WORLDS), None, raw={"cases.json": raw}), want)

    def test_name_length_cap(self):
        for n, want in ((40, None), (41, "bad_id")):
            cid = "k" * n
            d = {"declared": [{"case": cid, "arm_a": "PASS", "arm_b": "PASS", "class": "fresh"}]}
            with self.subTest(n=n):
                self.assertEqual(load_tmp_code(copy.deepcopy(BASE_WORLDS), {"cases": [one_case(cid)]}, d), want)


class CommandLine(unittest.TestCase):
    """Real exit codes from the shipped file."""

    def test_cli_valid_exit_0(self):
        proc = run_cli(["--case", VALID])
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))

    def test_cli_mismatch_exit_1(self):
        for name in ("row_swap", "class_swap", "missing_row"):
            with self.subTest(name=name):
                self.assertEqual(run_cli(["--case", os.path.join(MISMATCH, name)]).returncode, 1)

    def test_cli_every_bad_fixture_exit_2(self):
        for name, code in sorted(BAD_CODES.items()):
            with self.subTest(name=name):
                proc = run_cli(["--case", os.path.join(BAD, name)])
                self.assertEqual((proc.returncode, proc.stdout), (2, ""))
                self.assertEqual(len(proc.stderr.splitlines()), 1)
                self.assertTrue(proc.stderr.startswith("DENY %s: " % code), proc.stderr)

    def test_demo_twice_identical_and_committed(self):
        first, second = run_cli([], "demo.py"), run_cli([], "demo.py")
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertEqual(first.stdout, second.stdout)
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(first.stdout, fh.read())

    def test_demo_json_is_stable(self):
        first, second = run_cli(["--json"], "demo.py"), run_cli(["--json"], "demo.py")
        self.assertEqual(first.stdout, second.stdout)
        data = json.loads(first.stdout)
        self.assertEqual(data["gate"], "PASS")
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})


class MutantRunner(unittest.TestCase):
    """Crashes and timeouts are never kills."""

    def test_required_mutants_present(self):
        names = [m[0] for m in mutants.MUTANTS]
        for name in mutants.REQUIRED:
            with self.subTest(name=name):
                self.assertIn(name, names)
        self.assertEqual(len(set(names)), len(names))
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_timeout_is_not_a_kill(self):
        verdict = mutants.classify(None, "", True, "m")
        self.assertEqual(verdict, "TIMEOUT")
        self.assertFalse(mutants.is_killed(verdict))

    def test_crash_is_not_a_kill(self):
        verdict = mutants.classify(mutants.LOAD_FAILED, "", False, "m")
        self.assertEqual(verdict, "CRASH")
        self.assertFalse(mutants.is_killed(verdict))
        self.assertEqual(mutants.classify(1, "LOAD-MARKER m\n{\"failures\": 0, \"errors\": 2}\n", False, "m"), "CRASH")

    def test_kill_needs_load_marker_and_failure(self):
        body = "{\"failures\": 3, \"errors\": 0}\n"
        self.assertEqual(mutants.classify(1, "LOAD-MARKER m\n" + body, False, "m"), "KILLED-behaviour")
        self.assertEqual(mutants.classify(1, body, False, "m"), "CRASH")
        self.assertEqual(mutants.classify(1, "LOAD-MARKER other\n" + body, False, "m"), "CRASH")
        self.assertEqual(mutants.classify(0, "LOAD-MARKER m\n{\"failures\": 0, \"errors\": 0}\n", False, "m"),
                         "SURVIVED")

    def test_tally_counts_separately(self):
        self.assertEqual(mutants.tally(["KILLED-behaviour", "CRASH", "TIMEOUT", "SURVIVED", "CRASH"]),
                         {"KILLED-behaviour": 1, "CRASH": 2, "TIMEOUT": 1, "SURVIVED": 1})


if __name__ == "__main__":
    unittest.main()
