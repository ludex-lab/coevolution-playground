"""Tests for use_gate (stdlib unittest). Run: python3 -B -m unittest test_use_gate"""

import contextlib
import copy
import hashlib
import io
import itertools
import random
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import mutants
import use_gate
from use_gate import Deny

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
BAD = os.path.join(FIX, "bad")
MISMATCH = os.path.join(FIX, "mismatch")
STDERR_RE = re.compile(r"^DENY [a-z_]+: \S")

D, U = "deletable", "still_used"

# The planted table, written out here independently of the fixtures.
DECLARED = {
    "primes.sieve_step": ("same_module_use", D, U),
    "primes.sieve": ("cross_module_use", U, U),
    "primes.prime_count": ("cross_module_use", U, U),
    "primes.old_bound": ("unused", D, D),
    "primes.bound": ("unused", D, D),
    "primes.Bound": ("cross_module_use", U, U),
    "primes.gcd_rec": ("self_only", D, D),
    "primes.leaf": ("cross_module_use", U, U),
    "primes.legacy_hook": ("deleted_module_only", U, D),
    "zeta.euler_product": ("cross_module_use", U, U),
    "zeta.dirichlet_rec": ("same_module_use", D, U),
    "zeta.partial_sum": ("deleted_module_only", U, D),
    "zeta.even_aux": ("same_module_use", D, U),
    "zeta.odd_aux": ("same_module_use", D, U),
    "zeta.sieve": ("cross_module_use", U, U),
    "zeta.tail": ("same_module_use", D, U),
    "zeta.Tail": ("same_module_use", D, U),
    "zeta.probe_feed": ("cross_module_use", U, U),
    "zeta.tail_sum": ("cross_module_use", U, U),
    "scratch.try_sum": ("unused", D, D),
    "scratch.try_helper": ("deleted_module_only", D, D),
    "scratch.probe": ("cross_module_use", U, U),
    "legacy.old_sum": ("self_only", D, D),
    "legacy.bridge": ("cross_module_use", U, U),
    "legacy.core_step": ("same_module_use", D, U),
    "scratchpad.note": ("unused", D, D),
    "main_thm.statement": ("root", U, U),
}
HELD = ["scratch.probe", "legacy.bridge", "legacy.core_step"]

BAD_CODES = {
    "bad_bom": "bad_bom", "bad_cr": "bad_cr", "bad_encoding": "bad_encoding", "bad_json": "bad_json",
    "bad_pins_line": "bad_pins", "decl_bad_name": "bad_id", "decl_dotted": "bad_id",
    "decl_not_string": "bad_type", "declared_bool_verdict": "bad_declared",
    "declared_decl_number": "bad_type", "declared_duplicate_row": "duplicate_id",
    "declared_empty": "bad_field", "declared_extra_field": "bad_field",
    "declared_not_object": "bad_type", "declared_unknown_class": "bad_declared",
    "declared_unknown_verdict": "bad_declared", "deleted_duplicate": "duplicate_id",
    "deleted_not_list": "bad_type", "deleted_number": "bad_type", "deleted_unknown_module": "bad_module",
    "duplicate_decl": "duplicate_id", "duplicate_key": "duplicate_key", "duplicate_module": "duplicate_id",
    "duplicate_use": "duplicate_id", "missing_index": "missing_file", "module_empty": "empty_module",
    "module_extra_field": "bad_field", "module_name_number": "bad_type", "module_name_upper": "bad_id",
    "modules_empty": "bad_field", "modules_not_list": "bad_type", "nan_constant": "bad_json",
    "no_pins": "unpinned", "pin_mismatch": "pin_mismatch", "pin_missing": "unpinned",
    "root_deleted": "root_deleted", "root_duplicate": "duplicate_id", "root_unknown": "unknown_decl",
    "size_mismatch": "pin_mismatch", "too_deep": "too_deep", "too_large": "too_large",
    "too_many_decls": "too_many", "too_many_modules": "too_many", "too_many_uses": "too_many",
    "top_extra_field": "bad_field", "top_no_roots": "bad_field", "use_bare_name": "bad_ref",
    "use_case_changed": "unknown_decl", "use_extra_field": "bad_field", "use_not_object": "bad_type",
    "use_padded_name": "bad_ref", "use_unknown_used": "unknown_decl", "use_unknown_user": "unknown_decl",
    "use_used_null": "bad_type",
}

MISMATCH_CASES = ("arm_b_reads_like_a", "case_revert", "casefold_twin_declared_used", "class_swap",
                  "deleted_user_declared_used", "extra_row", "held_user_declared_gone", "missing_row",
                  "row_swap", "self_ref_declared_used", "single_pass_declared")


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = use_gate.main(argv)
    return rc, out.getvalue(), err.getvalue()


def load_valid_index():
    with open(os.path.join(VALID, "index.json"), "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def index_of(obj):
    return use_gate.parse_index(copy.deepcopy(obj))


def held_index(obj):
    idx = index_of(obj)
    return use_gate.with_held(idx, use_gate.users_index(idx))


def reference(obj):
    """Brute-force reference written as reachability, not as the gate's fixed-point loop.

    A deleted-module declaration is held when a chain of uses reaches it from any
    declaration outside the deleted modules, passing only through deleted-module
    declarations (self-loops skipped). Then classes and arms follow from who is alive.
    """
    home = {"%s.%s" % (m["name"], d): m["name"] for m in obj["modules"] for d in m["declarations"]}
    deleted = set(obj["deleted_modules"])
    roots = set(obj["roots"])
    edges = [(u["user"], u["used"]) for u in obj["uses"]]
    reached = set()
    frontier = [x for x in home if home[x] not in deleted]
    while frontier:
        x = frontier.pop()
        for u, t in edges:
            if u == x and t != x and home[t] in deleted and t not in reached:
                reached.add(t)
                frontier.append(t)
    out = {}
    for x in home:
        others = [u for u, t in edges if t == x and u != x]
        alive = [u for u in others if home[u] not in deleted or u in reached]
        a = U if x in roots or any(home[u] != home[x] for u, t in edges if t == x) else D
        b = U if x in roots or alive else D
        if x in roots:
            c = "root"
        elif any(home[u] != home[x] for u in alive):
            c = "cross_module_use"
        elif alive:
            c = "same_module_use"
        elif others:
            c = "deleted_module_only"
        elif (x, x) in edges:
            c = "self_only"
        else:
            c = "unused"
        out[x] = (c, a, b)
    return out, reached


def oracle_violations(obj, table):
    """Independent safety oracle over a final table: does anything that stays use something removed?

    Removed = every declaration arm B calls deletable (deleting all of them at once,
    together with the unheld part of the deleted modules). A declaration that stays
    and uses a removed one, other than itself, would break the build. It also checks
    that nothing in a deleted module is held without any user. It does not demand
    that holding be minimal: arm B reads direct uses, so a deletable holder can
    still hold (conservative, never unsafe).
    """
    removed = {d for d, row in table.items() if row[2] == D}
    bad = [(u["user"], u["used"]) for u in obj["uses"]
           if u["user"] != u["used"] and u["user"] not in removed and u["used"] in removed]
    deleted = set(obj["deleted_modules"])
    for m in obj["modules"]:
        if m["name"] in deleted:
            for d in m["declarations"]:
                q = "%s.%s" % (m["name"], d)
                if table[q][2] == U and not any(u["used"] == q and u["user"] != q for u in obj["uses"]):
                    bad.append(("held with no user at all", q))
    return bad


def random_worlds(seed, count):
    rnd = random.Random(seed)
    worlds = []
    for _ in range(count):
        n_mod = rnd.randint(2, 4)
        mods = [("m%d" % i, ["d%d" % j for j in range(rnd.randint(1, 3))]) for i in range(n_mod)]
        decls = ["%s.%s" % (m, d) for m, ds in mods for d in ds]
        uses = [(u, t) for u in decls for t in decls if rnd.random() < 0.3]
        deleted = [m for m, _ in mods if rnd.random() < 0.4]
        live = [d for d in decls if d.split(".")[0] not in deleted]
        roots = [d for d in live if rnd.random() < 0.2]
        worlds.append(tiny(mods, uses, deleted, roots))
    return worlds


def verdicts(obj):
    return {r["decl"]: (r["class"], r["arm_a"], r["arm_b"]) for r in use_gate.evaluate(index_of(obj))}


def tiny(decls_by_module, uses, deleted=(), roots=()):
    return {"modules": [{"name": m, "declarations": list(ds)} for m, ds in decls_by_module],
            "uses": [{"user": u, "used": d} for u, d in uses],
            "deleted_modules": list(deleted), "roots": list(roots)}


def write_case(folder, index_obj, declared_rows):
    files = {"index.json": (json.dumps(index_obj, indent=1) + "\n").encode("utf-8"),
             "declared.json": (json.dumps({"declared": declared_rows}, indent=1) + "\n").encode("utf-8")}
    lines = []
    for name in sorted(files):
        with open(os.path.join(folder, name), "wb") as fh:
            fh.write(files[name])
        lines.append("%s  %d  %s" % (hashlib.sha256(files[name]).hexdigest(), len(files[name]), name))
    with open(os.path.join(folder, "pins.txt"), "wb") as fh:
        fh.write(("\n".join(lines) + "\n").encode("ascii"))


def rows_for(obj):
    return [{"decl": r["decl"], "class": r["class"], "arm_a": r["arm_a"], "arm_b": r["arm_b"]}
            for r in use_gate.evaluate(index_of(obj))]


class PlantedCases(unittest.TestCase):
    def setUp(self):
        self.v = verdicts(load_valid_index())

    def test_planted_table_matches_hand_written_table(self):
        self.assertEqual(self.v, DECLARED)

    def test_case_i_used_only_in_own_module(self):
        self.assertEqual(self.v["primes.sieve_step"], ("same_module_use", D, U))

    def test_case_ii_used_from_another_module(self):
        self.assertEqual(self.v["primes.sieve"], ("cross_module_use", U, U))

    def test_case_iii_truly_unused(self):
        self.assertEqual(self.v["primes.old_bound"], ("unused", D, D))
        self.assertEqual(self.v["scratch.try_sum"], ("unused", D, D))

    def test_case_iv_self_reference_alone_is_deletable(self):
        self.assertEqual(self.v["primes.gcd_rec"], ("self_only", D, D))
        self.assertFalse(use_gate.SELF_USE_HOLDS)

    def test_self_reference_does_not_hide_a_same_module_use(self):
        self.assertEqual(self.v["zeta.dirichlet_rec"], ("same_module_use", D, U))

    def test_case_v_use_from_a_deleted_module_does_not_count_on_b(self):
        self.assertEqual(self.v["zeta.partial_sum"], ("deleted_module_only", U, D))

    def test_case_v_inside_deleted_module(self):
        self.assertEqual(self.v["scratch.try_helper"], ("deleted_module_only", D, D))

    def test_delete_set_that_breaks_a_survivor_is_still_used(self):
        self.assertEqual(self.v["scratch.probe"], ("cross_module_use", U, U))
        rows = use_gate.evaluate(index_of(load_valid_index()))
        self.assertEqual(use_gate.broken_by_delete_set(rows, "arm_b"), HELD)

    def test_mutual_recursion_is_conservative_on_b(self):
        self.assertEqual(self.v["zeta.even_aux"], ("same_module_use", D, U))
        self.assertEqual(self.v["zeta.odd_aux"], ("same_module_use", D, U))

    def test_names_are_case_sensitive(self):
        self.assertEqual(self.v["primes.Bound"], ("cross_module_use", U, U))
        self.assertEqual(self.v["primes.bound"], ("unused", D, D))

    def test_root_is_still_used_on_both_arms(self):
        self.assertEqual(self.v["main_thm.statement"], ("root", U, U))

    def test_cross_beats_same_module_in_class_order(self):
        idx = held_index(load_valid_index())
        users = use_gate.users_index(idx)
        hits = use_gate.matched_classes("primes.prime_count", idx, users)
        self.assertEqual(hits, {"cross_module_use", "same_module_use"})
        self.assertEqual(self.v["primes.prime_count"][0], "cross_module_use")

    def test_class_order_is_fixed(self):
        self.assertEqual(use_gate.CLASS_ORDER, ("root", "cross_module_use", "same_module_use",
                                                "deleted_module_only", "self_only", "unused"))
        self.assertEqual(use_gate.SELF_USE_HOLDS, False)

    def test_summary_counts(self):
        rows = use_gate.evaluate(index_of(load_valid_index()))
        self.assertEqual(use_gate.summary(rows), {"declarations": 27, "arm_a_deletable": 14, "arm_b_deletable": 9,
                                                  "a_deletable_b_still_used": 7, "a_still_used_b_deletable": 2})

    def test_m1_use_from_a_held_declaration_counts(self):
        # scratch.probe sits in a deleted module but the root uses it, so it stays; its use holds probe_feed.
        self.assertEqual(self.v["zeta.probe_feed"], ("cross_module_use", U, U))

    def test_fixed_point_holds_a_chain_inside_a_deleted_module(self):
        self.assertEqual(self.v["legacy.bridge"], ("cross_module_use", U, U))
        self.assertEqual(self.v["legacy.core_step"], ("same_module_use", D, U))
        self.assertEqual(self.v["primes.leaf"], ("cross_module_use", U, U))
        idx = held_index(load_valid_index())
        self.assertEqual(sorted(idx["held"]), sorted(HELD))

    def test_two_deleted_modules_both_count(self):
        self.assertEqual(self.v["primes.legacy_hook"], ("deleted_module_only", U, D))
        self.assertEqual(self.v["zeta.partial_sum"], ("deleted_module_only", U, D))

    def test_l1_same_bare_name_in_another_module_is_not_self(self):
        self.assertEqual(self.v["zeta.sieve"], ("cross_module_use", U, U))

    def test_l1_case_twin_is_not_self(self):
        self.assertEqual(self.v["zeta.tail"], ("same_module_use", D, U))

    def test_l2_module_name_prefix_is_not_deleted(self):
        # scratchpad survives; only scratch is deleted
        self.assertEqual(self.v["zeta.tail_sum"], ("cross_module_use", U, U))
        self.assertEqual(self.v["scratchpad.note"], ("unused", D, D))

    def test_l3_self_use_inside_a_deleted_module_is_self_only(self):
        self.assertEqual(self.v["legacy.old_sum"], ("self_only", D, D))


class ArmSemantics(unittest.TestCase):
    def test_arm_a_never_reads_same_module_uses(self):
        obj = tiny([("m", ["a", "b"])], [("m.a", "m.b"), ("m.b", "m.a")])
        v = verdicts(obj)
        self.assertEqual(v["m.a"][1], D)
        self.assertEqual(v["m.b"][1], D)

    def test_arm_a_counts_users_in_deleted_modules(self):
        obj = tiny([("m", ["a"]), ("n", ["b"])], [("n.b", "m.a")], deleted=["n"])
        self.assertEqual(verdicts(obj)["m.a"], ("deleted_module_only", U, D))

    def test_arm_b_same_module_use_holds(self):
        obj = tiny([("m", ["a", "b"])], [("m.a", "m.b")])
        self.assertEqual(verdicts(obj)["m.b"], ("same_module_use", D, U))

    def test_arm_b_cross_module_use_holds(self):
        obj = tiny([("m", ["a"]), ("n", ["b"])], [("n.b", "m.a")])
        self.assertEqual(verdicts(obj)["m.a"], ("cross_module_use", U, U))

    def test_deleted_user_beats_self_in_class_order(self):
        obj = tiny([("m", ["a"]), ("n", ["b"])], [("m.a", "m.a"), ("n.b", "m.a")], deleted=["n"])
        self.assertEqual(verdicts(obj)["m.a"], ("deleted_module_only", U, D))

    def test_whole_module_deleted_together(self):
        obj = tiny([("m", ["a", "b"]), ("n", ["c"])], [("m.a", "m.b")], deleted=["m"])
        v = verdicts(obj)
        self.assertEqual(v["m.b"], ("deleted_module_only", D, D))

    def test_exhaustive_small_worlds_against_brute_force(self):
        # modules m = {a, b}, n = {c}; every subset of the 9 possible uses, with no module, n or m deleted.
        decls = ["m.a", "m.b", "n.c"]
        edges = [(u, d) for u in decls for d in decls]
        checked = 0
        for mask in range(1 << len(edges)):
            uses = [e for i, e in enumerate(edges) if mask >> i & 1]
            for deleted in ((), ("n",), ("m",)):
                obj = tiny([("m", ["a", "b"]), ("n", ["c"])], uses, deleted)
                got = verdicts(obj)
                want, _ = reference(obj)
                if got != want:
                    self.fail("mask %d deleted %s: got %s want %s" % (mask, deleted, got, want))
                checked += len(got)
        self.assertEqual(checked, 512 * 3 * 3)

    def test_sweep_with_two_deleted_modules_and_roots(self):
        decls = ["m.a", "n.b", "p.c"]
        edges = [(u, d) for u in decls for d in decls if u != d]
        for mask in range(1 << len(edges)):
            uses = [e for i, e in enumerate(edges) if mask >> i & 1]
            for deleted, roots in ((("n", "p"), ()), (("n", "p"), ("m.a",)), (("p", "n"), ("m.a",))):
                obj = tiny([("m", ["a"]), ("n", ["b"]), ("p", ["c"])], uses, deleted, roots)
                want, _ = reference(obj)
                self.assertEqual(verdicts(obj), want, (mask, deleted, roots))

    def test_oracle_no_staying_declaration_uses_a_removed_one(self):
        worlds = [load_valid_index()]
        for name in MISMATCH_CASES:
            with open(os.path.join(MISMATCH, name, "index.json"), "rb") as fh:
                worlds.append(json.loads(fh.read()))
        worlds += random_worlds(20261201, 400)
        held_seen = 0
        for k, obj in enumerate(worlds):
            table = verdicts(obj)
            self.assertEqual(oracle_violations(obj, table), [], k)
            rows = use_gate.evaluate(index_of(obj))
            self.assertEqual(use_gate.unsafe_uses(rows, index_of(obj)), [], k)
            held_seen += sum(1 for r in rows if r["held"])
        self.assertGreater(held_seen, 50)

    def test_oracle_catches_the_r1_rule(self):
        # The r1 rule (any user in a deleted module is gone) on the revert case breaks the build.
        with open(os.path.join(MISMATCH, "case_revert", "index.json"), "rb") as fh:
            obj = json.loads(fh.read())
        r1_table = {"zeta.partial_sum": ("deleted_module_only", U, D), "scratch.probe": ("cross_module_use", U, U),
                    "main_thm.statement": ("root", U, U)}
        self.assertEqual(oracle_violations(obj, r1_table), [("scratch.probe", "zeta.partial_sum")])
        self.assertEqual(verdicts(obj)["zeta.partial_sum"], ("cross_module_use", U, U))

    def test_unsafe_uses_fails_the_gate(self):
        idx = index_of(tiny([("m", ["a", "b"])], [("m.a", "m.b")]))
        rows = [{"decl": "m.a", "arm_b": U}, {"decl": "m.b", "arm_b": D}]
        self.assertEqual(use_gate.unsafe_uses(rows, idx), ["m.a uses m.b"])
        rows = [{"decl": "m.a", "arm_b": D}, {"decl": "m.b", "arm_b": D}]
        self.assertEqual(use_gate.unsafe_uses(rows, idx), [])

    def test_gate_fails_when_the_safety_check_finds_a_use(self):
        saved = use_gate.unsafe_uses
        use_gate.unsafe_uses = lambda rows, index: ["m.a uses m.b"]
        try:
            rc, out, err = run_main(["--case", VALID])
        finally:
            use_gate.unsafe_uses = saved
        self.assertEqual((rc, err), (1, ""))
        self.assertIn("- unsafe: m.a uses m.b", out)
        self.assertIn("- gate: FAIL", out)

    def test_held_set_is_least_fixed_point(self):
        # two deleted-module declarations that only use each other are not held by each other
        obj = tiny([("m", ["a"]), ("n", ["x", "y"])], [("n.x", "n.y"), ("n.y", "n.x")], deleted=["n"])
        self.assertEqual(held_index(obj)["held"], frozenset())
        self.assertEqual(verdicts(obj)["n.x"], ("deleted_module_only", D, D))
        # a chain of three, held from outside, needs three rounds
        obj = tiny([("m", ["a"]), ("n", ["x", "y", "z"])], [("m.a", "n.x"), ("n.x", "n.y"), ("n.y", "n.z")],
                   deleted=["n"])
        self.assertEqual(held_index(obj)["held"], frozenset(["n.x", "n.y", "n.z"]))

    def test_b_deletable_implies_no_surviving_other_user(self):
        idx = held_index(load_valid_index())
        users = use_gate.users_index(idx)
        for decl in idx["decls"]:
            if use_gate.arm_b(decl, idx, users) == D:
                for u in users.get(decl, []):
                    self.assertTrue(u == decl or (idx["module_of"][u] in idx["deleted"] and u not in idx["held"]), decl)

    def test_reverse_lookup_is_exact_string(self):
        idx = index_of(load_valid_index())
        users = use_gate.users_index(idx)
        self.assertEqual(users.get("primes.Bound"), ["main_thm.statement"])
        self.assertIsNone(users.get("primes.bound"))
        self.assertEqual(use_gate.norm("primes.Bound"), "primes.Bound")


class Gate(unittest.TestCase):
    def test_valid_case_passes_and_matches_verdicts_md(self):
        rc, out, err = run_main(["--case", VALID])
        self.assertEqual((rc, err), (0, ""))
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(out, fh.read())

    def test_json_mode(self):
        rc, out, err = run_main(["--case", VALID, "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["gate"], "PASS")
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(data["broken_by_delete_set"], HELD)
        self.assertEqual(data["unsafe_uses"], [])
        self.assertEqual({r["decl"]: (r["class"], r["arm_a"], r["arm_b"]) for r in data["rows"]}, DECLARED)

    def test_mismatch_fixture_set(self):
        self.assertEqual(sorted(os.listdir(MISMATCH)), sorted(MISMATCH_CASES))

    def test_every_mismatch_exits_1(self):
        for name in MISMATCH_CASES:
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(MISMATCH, name)])
                self.assertEqual((rc, err), (1, ""))
                self.assertIn("- gate: FAIL", out)
                self.assertIn("- differs: ", out)

    def test_row_swap_has_equal_counts_and_still_fails(self):
        with open(os.path.join(MISMATCH, "row_swap", "declared.json"), "rb") as fh:
            declared = use_gate.parse_declared(json.loads(fh.read()))
        observed = use_gate.observed_table(use_gate.evaluate(index_of(load_valid_index())))
        self.assertEqual(use_gate.verdict_counts(declared), use_gate.verdict_counts(observed))
        self.assertEqual(len(use_gate.compare_tables(observed, declared)), 2)

    def test_case_revert_fails_and_holds_partial_sum(self):
        rc, out, err = run_main(["--case", os.path.join(MISMATCH, "case_revert")])
        self.assertEqual((rc, err), (1, ""))
        self.assertIn("zeta.partial_sum: observed cross_module_use/still_used/still_used", out)
        self.assertIn("- surviving uses of an arm B deletable declaration: 0", out)

    def test_compare_uses_union_of_names(self):
        obs = {"m.a": ("unused", D, D)}
        self.assertEqual(use_gate.compare_tables(obs, {}), ["m.a: observed but not declared"])
        self.assertEqual(use_gate.compare_tables({}, obs), ["m.a: declared but not observed"])

    def test_mismatch_cli_exit_code(self):
        rc, out, err = run_main(["--case", os.path.join(MISMATCH, "self_ref_declared_used")])
        self.assertEqual(rc, 1)
        self.assertIn("primes.gcd_rec: observed self_only/deletable/deletable", out)

    def test_bad_fixture_set(self):
        self.assertEqual(sorted(os.listdir(BAD)), sorted(BAD_CODES))

    def test_every_bad_fixture_is_deny_exit_2(self):
        for name, code in sorted(BAD_CODES.items()):
            with self.subTest(name=name):
                rc, out, err = run_main(["--case", os.path.join(BAD, name)])
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                lines = err.splitlines()
                self.assertEqual(len(lines), 1, err)
                self.assertRegex(lines[0], STDERR_RE)
                self.assertTrue(lines[0].startswith("DENY %s: " % code), lines[0])

    def test_usage_errors_deny(self):
        for argv in ([], ["--case"], ["--lint", "fixtures/valid"], ["--case", "fixtures/valid", "extra"]):
            with self.subTest(argv=argv):
                rc, out, err = run_main(argv)
                self.assertEqual((rc, out), (2, ""))
                self.assertTrue(err.startswith("DENY usage: "))

    def test_missing_case_folder(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out, err = run_main(["--case", os.path.join(d, "nope")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_case: "))

    def test_timeout_declared_deny(self):
        self.assertEqual(use_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(use_gate.ON_EXPIRY_ACCEPTED, ("DENY",))
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_other_on_expiry_is_refused(self):
        saved = use_gate.ON_EXPIRY
        for value in ("HOLD", "PASS", "deny", ""):
            with self.subTest(value=value):
                use_gate.ON_EXPIRY = value
                try:
                    rc, out, err = run_main(["--case", VALID])
                finally:
                    use_gate.ON_EXPIRY = saved
                self.assertEqual((rc, out), (2, ""))
                self.assertTrue(err.startswith("DENY bad_config: "))

    def test_pin_hash_checked_even_when_size_matches(self):
        with tempfile.TemporaryDirectory() as d:
            write_case(d, load_valid_index(), [])
            with open(os.path.join(d, "index.json"), "rb") as fh:
                data = fh.read()
            with open(os.path.join(d, "index.json"), "wb") as fh:
                fh.write(data.replace(b"gcd_rec", b"gcd_reC"))
            rc, out, err = run_main(["--case", d])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY pin_mismatch: "))

    def test_demo_runs_twice_identically(self):
        runs = [subprocess.run([sys.executable, "-B", "demo.py"], cwd=HERE, capture_output=True, timeout=60)
                for _ in range(2)]
        self.assertEqual(runs[0].returncode, 0)
        self.assertEqual(runs[0].stdout, runs[1].stdout)
        with open(os.path.join(HERE, "verdicts.md"), "rb") as fh:
            self.assertEqual(runs[0].stdout, fh.read())

    def test_cli_deny_on_disk(self):
        proc = subprocess.run([sys.executable, "-B", "use_gate.py", "--case", os.path.join(BAD, "root_deleted")],
                              cwd=HERE, capture_output=True, text=True, timeout=60)
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertEqual(proc.stderr, "DENY root_deleted: roots 1 is a root inside a deleted module\n")


class Caps(unittest.TestCase):
    def run_obj(self, obj):
        try:
            declared = rows_for(obj)
        except Deny:
            declared = [{"decl": "x.y", "class": "unused", "arm_a": D, "arm_b": D}]
        with tempfile.TemporaryDirectory() as d:
            write_case(d, obj, declared)
            return run_main(["--case", d])

    def test_module_cap(self):
        at = tiny([("m%d" % i, ["a"]) for i in range(32)], [])
        self.assertEqual(self.run_obj(at)[0], 0)
        over = tiny([("m%d" % i, ["a"]) for i in range(33)], [])
        self.assertTrue(self.run_obj(over)[2].startswith("DENY too_many: "))

    def test_declaration_cap(self):
        at = tiny([("m", ["d%d" % i for i in range(256)])], [])
        self.assertEqual(self.run_obj(at)[0], 0)
        over = tiny([("m", ["d%d" % i for i in range(257)])], [])
        self.assertTrue(self.run_obj(over)[2].startswith("DENY too_many: "))

    def test_use_cap(self):
        names = ["d%d" % i for i in range(33)]
        pairs = [("m." + a, "m." + b) for a in names for b in names]
        self.assertEqual(self.run_obj(tiny([("m", names)], pairs[:1024]))[0], 0)
        self.assertTrue(self.run_obj(tiny([("m", names)], pairs[:1025]))[2].startswith("DENY too_many: "))

    def test_depth_cap(self):
        self.assertEqual(use_gate.json_depth("[" * 6 + "]" * 6), 6)
        with self.assertRaises(Deny) as cm:
            use_gate.json_depth("[" * 7 + "]" * 7)
        self.assertEqual(cm.exception.code, "too_deep")
        self.assertEqual(use_gate.json_depth('["[[[[[[[[[["]'), 1)

    def test_deep_input_has_no_recursion_error(self):
        with self.assertRaises(Deny) as cm:
            use_gate.parse_json_bytes(b"[" * 200000 + b"]" * 200000, "index.json")
        self.assertEqual(cm.exception.code, "too_deep")

    def test_size_cap(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "f")
            with open(path, "wb") as fh:
                fh.write(b" " * 65536)
            self.assertEqual(len(use_gate.read_capped(path, "f")), 65536)
            with open(path, "wb") as fh:
                fh.write(b" " * 65537)
            with self.assertRaises(Deny) as cm:
                use_gate.read_capped(path, "f")
        self.assertEqual(cm.exception.code, "too_large")


class Parsing(unittest.TestCase):
    def deny_code(self, obj):
        with self.assertRaises(Deny) as cm:
            use_gate.parse_index(obj)
        return cm.exception.code

    def test_unknown_use_target_is_refused(self):
        obj = tiny([("m", ["a"])], [("m.a", "m.b")])
        self.assertEqual(self.deny_code(obj), "unknown_decl")

    def test_case_changed_reference_is_refused(self):
        obj = tiny([("m", ["a"])], [("m.a", "m.A")])
        self.assertEqual(self.deny_code(obj), "unknown_decl")

    def test_deleted_module_must_be_declared(self):
        obj = tiny([("m", ["a"])], [], deleted=["n"])
        self.assertEqual(self.deny_code(obj), "bad_module")

    def test_root_must_be_declared_and_survive(self):
        self.assertEqual(self.deny_code(tiny([("m", ["a"])], [], roots=["m.b"])), "unknown_decl")
        self.assertEqual(self.deny_code(tiny([("m", ["a"])], [], deleted=["m"], roots=["m.a"])), "root_deleted")

    def test_type_checked_before_lookup(self):
        for bad in (None, 3, ["m.a"], {"m": "a"}, True):
            with self.subTest(bad=bad):
                obj = tiny([("m", ["a"])], [])
                obj["uses"] = [{"user": "m.a", "used": bad}]
                self.assertEqual(self.deny_code(obj), "bad_type")

    def test_bool_is_not_a_verdict(self):
        with self.assertRaises(Deny) as cm:
            use_gate.parse_declared({"declared": [{"decl": "m.a", "class": "unused", "arm_a": True, "arm_b": D}]})
        self.assertEqual(cm.exception.code, "bad_declared")

    def test_duplicate_json_key(self):
        with self.assertRaises(Deny) as cm:
            use_gate.parse_json_bytes(b'{"a": 1, "a": 2}', "index.json")
        self.assertEqual(cm.exception.code, "duplicate_key")

    def test_raw_byte_fixtures_hold_their_bytes(self):
        with open(os.path.join(BAD, "bad_bom", "index.json"), "rb") as fh:
            self.assertTrue(fh.read().startswith(b"\xef\xbb\xbf"))
        with open(os.path.join(BAD, "bad_cr", "index.json"), "rb") as fh:
            self.assertIn(b"\r\n", fh.read())
        with open(os.path.join(BAD, "bad_encoding", "index.json"), "rb") as fh:
            self.assertIn(b"\xff", fh.read())


class MutantRunner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "x"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))

    def test_load_failure_is_a_crash(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "x"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_missing_load_marker_is_a_crash(self):
        self.assertEqual(mutants.classify(0, '{"failures": 3, "errors": 0}\n', False, "x"), "CRASH")

    def test_errors_only_is_a_crash(self):
        out = 'LOAD-MARKER x\n{"failures": 0, "errors": 2}\n'
        self.assertEqual(mutants.classify(1, out, False, "x"), "CRASH")

    def test_failure_is_a_kill(self):
        out = 'LOAD-MARKER x\n{"failures": 1, "errors": 0}\n'
        self.assertEqual(mutants.classify(1, out, False, "x"), "KILLED-behaviour")
        self.assertTrue(mutants.is_killed("KILLED-behaviour"))

    def test_clean_run_survives(self):
        out = 'LOAD-MARKER x\n{"failures": 0, "errors": 0}\n'
        self.assertEqual(mutants.classify(0, out, False, "x"), "SURVIVED")

    def test_required_mutants_listed(self):
        names = [m[0] for m in mutants.MUTANTS]
        for req in ("same_module_ignored", "cross_module_ignored", "self_ref_policy_flip",
                    "table_compare_counts_only", "casefold_names", "deleted_module_use_counted",
                    "self_by_bare_name", "self_casefold", "last_deleted_only", "deleted_prefix",
                    "class_deleted_before_self", "fixed_point_single_pass", "r1_rule_deleted_users_gone"):
            self.assertIn(req, mutants.REQUIRED)
            self.assertIn(req, names)
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(names), 10)


if __name__ == "__main__":
    unittest.main()
