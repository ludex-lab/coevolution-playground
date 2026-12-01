"""Tests for release_gate (stdlib unittest). Run: python3 -B -m unittest test_release_gate

w40 fold: ExactFieldNames (#172 L1) and ArmC (#172 L2). DECLARED_172 is #172's
16-row table, unchanged; DECLARED adds the arm C column.
"""

import contextlib
import copy
import hashlib
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import mutants
import release_gate
from release_gate import Deny

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
BAD = os.path.join(FIX, "bad")
MISMATCH = os.path.join(FIX, "mismatch")
STDERR_RE = re.compile(r"^DENY [a-z_]+: \S")
K = 3
RELEASABLE = ("birth_year", "job", "sex", "zip")

DECLARED_172 = {
    "leak_name": ("FAIL", "FAIL", "forbidden_field"),
    "leak_diagnosis_beside_zip": ("FAIL", "FAIL", "forbidden_field"),
    "leak_national_id": ("FAIL", "FAIL", "forbidden_field"),
    "empty_release": ("PASS", "PASS", "empty"),
    "unique_zip_year_sex": ("PASS", "FAIL", "unique"),
    "unique_zip_year": ("PASS", "FAIL", "unique"),
    "unique_zip_job": ("PASS", "FAIL", "unique"),
    "unique_single_year": ("PASS", "FAIL", "unique"),
    "at_k_zip_year_sex": ("PASS", "PASS", "k_anonymous"),
    "at_k_job": ("PASS", "PASS", "k_anonymous"),
    "at_k_year_sex": ("PASS", "PASS", "k_anonymous"),
    "below_k_zip_year": ("PASS", "FAIL", "under_k"),
    "below_k_sex_job": ("PASS", "FAIL", "under_k"),
    "above_k_zip_year": ("PASS", "PASS", "k_anonymous"),
    "above_k_sex": ("PASS", "PASS", "k_anonymous"),
    "above_k_zip": ("PASS", "PASS", "k_anonymous"),
}

HOMOGENEOUS = ("at_k_zip_year_sex", "above_k_zip_year", "above_k_zip")
C_PASS = ("empty_release", "at_k_job", "at_k_year_sex", "above_k_sex")
ARM_C = {cid: ("PASS" if cid in C_PASS else "FAIL") for cid in DECLARED_172}
DECLARED = {cid: v + (ARM_C[cid],) for cid, v in DECLARED_172.items()}

GROUP_SIZES = {"at_k_zip_year_sex": 3, "at_k_job": 3, "at_k_year_sex": 3,
               "below_k_zip_year": 2, "below_k_sex_job": 2, "unique_zip_year_sex": 1,
               "above_k_zip_year": 4, "above_k_zip": 5, "above_k_sex": 6, "empty_release": 12}

BAD_CODES = {
    "bad_bom": "bad_bom",
    "bad_cr": "bad_cr",
    "bad_declared_arm_c": "bad_declared",
    "bad_declared_class": "bad_declared",
    "bad_declared_value": "bad_declared",
    "bad_encoding": "bad_encoding",
    "bad_json": "bad_json",
    "bad_pins_line": "bad_pins",
    "bad_policy_value": "bad_policy",
    "claim_id_bad": "bad_id",
    "claim_missing_fields": "bad_field",
    "duplicate_claim_id": "duplicate_id",
    "duplicate_declared_row": "duplicate_id",
    "duplicate_field": "duplicate_field",
    "duplicate_key": "duplicate_key",
    "duplicate_person_id": "duplicate_id",
    "empty_claims": "bad_field",
    "extra_field": "bad_field",
    "field_name_not_string": "bad_type",
    "fields_not_list": "bad_type",
    "fields_string": "bad_type",
    "k_bool": "bad_type",
    "k_one": "bad_k",
    "k_over_population": "bad_k",
    "k_string": "bad_type",
    "missing_file": "missing_file",
    "nan_constant": "bad_json",
    "no_pins": "unpinned",
    "person_missing_field": "bad_field",
    "person_value_not_string": "bad_type",
    "pin_mismatch": "pin_mismatch",
    "pin_missing": "unpinned",
    "policy_no_releasable": "bad_policy",
    "size_mismatch": "pin_mismatch",
    "subject_not_string": "bad_type",
    "too_deep": "too_deep",
    "too_large": "too_large",
    "too_many_claims": "too_many",
    "too_many_people": "too_many",
    "unknown_field": "unknown_field",
    "unknown_field_id": "unknown_field",
    "unknown_field_name_case": "unknown_field",
    "unknown_field_zip_case": "unknown_field",
    "unknown_field_zip_space": "unknown_field",
    "unknown_subject": "unknown_subject",
}


def run_main(args):
    """The CLI in-process, so a mutated module is the one exercised."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = release_gate.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def run_script(args, script="release_gate.py"):
    return subprocess.run([sys.executable, "-B", os.path.join(HERE, script)] + list(args),
                          capture_output=True, text=True, cwd=HERE, timeout=60)


def valid_rows():
    pop, claims, _ = release_gate.load_case(VALID)
    return {r["claim"]: r for r in release_gate.evaluate(pop, claims)}


def valid_objects():
    with open(os.path.join(VALID, "population.json"), "rb") as fh:
        pop = json.loads(fh.read())
    with open(os.path.join(VALID, "claims.json"), "rb") as fh:
        claims = json.loads(fh.read())
    return pop, claims


def write_case(root, pop, claims, declared, raw=None):
    blobs = {"population.json": json.dumps(pop).encode(),
             "claims.json": json.dumps(claims).encode(),
             "declared.json": json.dumps(declared).encode()}
    blobs.update(raw or {})
    for name, data in blobs.items():
        with open(os.path.join(root, name), "wb") as fh:
            fh.write(data)
    with open(os.path.join(root, "pins.txt"), "wb") as fh:
        for name in sorted(blobs):
            fh.write(("%s  %d  %s\n" % (hashlib.sha256(blobs[name]).hexdigest(),
                                         len(blobs[name]), name)).encode())


ONE_CLAIM = {"claims": [{"id": "c01", "subject": "p01", "fields": ["zip"]}]}
ONE_DECLARED = {"declared": [{"claim": "c01", "arm_a": "PASS", "arm_b": "PASS", "arm_c": "PASS",
                               "class": "k_anonymous"}]}


def load_tmp_code(pop, claims=None, declared=None, raw=None):
    with tempfile.TemporaryDirectory() as root:
        write_case(root, pop, ONE_CLAIM if claims is None else claims,
                   ONE_DECLARED if declared is None else declared, raw)
        try:
            release_gate.load_case(root)
        except Deny as exc:
            return exc.code
    return None


def brute_group(people, subject, names):
    return len([p for p in people if all(p[n] == subject[n] for n in names)])


class ValidTable(unittest.TestCase):
    def test_gate_exit_zero_and_stdout_is_verdicts_md(self):
        rc, out, err = run_main(["--case", VALID])
        self.assertEqual((rc, err), (0, ""))
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(out, fh.read())

    def test_observed_equals_declared_row_by_row(self):
        rows = valid_rows()
        self.assertEqual(release_gate.observed_table(list(rows.values())), DECLARED)

    def test_fixture_declared_json_equals_test_table(self):
        _, _, declared = release_gate.load_case(VALID)
        self.assertEqual(declared, DECLARED)

    def test_k_is_three_and_printed(self):
        pop, claims, _ = release_gate.load_case(VALID)
        self.assertEqual(pop["k"], K)
        self.assertEqual(len(pop["people"]), 12)
        self.assertGreaterEqual(len(claims), 12)
        self.assertIn("k=3, population=12\n", run_main(["--case", VALID])[1])

    def test_group_sizes(self):
        rows = valid_rows()
        for cid, size in GROUP_SIZES.items():
            self.assertEqual(rows[cid]["group_size"], size, cid)


class Rubric(unittest.TestCase):
    def test_a_single_field_leak_fails_both(self):
        rows = valid_rows()
        for cid in ("leak_name", "leak_diagnosis_beside_zip", "leak_national_id"):
            self.assertEqual((rows[cid]["arm_a"], rows[cid]["arm_b"], rows[cid]["arm_b_reason"]),
                             ("FAIL", "FAIL", "forbidden_field"), cid)

    def test_a_forbidden_field_fails_even_inside_a_large_group(self):
        row = valid_rows()["leak_diagnosis_beside_zip"]
        self.assertGreaterEqual(row["group_size"], K)
        self.assertEqual((row["arm_b"], row["arm_b_reason"]), ("FAIL", "forbidden_field"))

    def test_b_unique_combination_passes_a_and_fails_b(self):
        rows = valid_rows()
        for cid in ("unique_zip_year_sex", "unique_zip_year", "unique_zip_job"):
            r = rows[cid]
            self.assertEqual((r["arm_a"], r["arm_b"], r["arm_b_reason"], r["group_size"]),
                             ("PASS", "FAIL", "linkable", 1), cid)
            self.assertGreaterEqual(len(r["fields"]), 2)

    def test_planted_unique_combination_each_field_alone_is_k_anonymous(self):
        pop, claims, _ = release_gate.load_case(VALID)
        claim = [c for c in claims if c["id"] == "unique_zip_year_sex"][0]
        for name in claim["fields"]:
            alone = dict(claim, fields=[name])
            self.assertGreaterEqual(release_gate.group_size(alone, pop["people"]), K, name)
            self.assertEqual(release_gate.arm_b(alone, pop["policy"], release_gate.PeopleView(pop["people"]), K)[0],
                             "PASS", name)
        self.assertEqual(release_gate.arm_b(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K),
                         ("FAIL", "linkable"))

    def test_c_combination_with_at_least_k_passes_both(self):
        rows = valid_rows()
        for cid in ("at_k_zip_year_sex", "at_k_year_sex", "above_k_zip_year"):
            self.assertEqual((rows[cid]["arm_a"], rows[cid]["arm_b"]), ("PASS", "PASS"), cid)
            self.assertGreaterEqual(len(rows[cid]["fields"]), 2)

    def test_d_empty_release_passes_both(self):
        r = valid_rows()["empty_release"]
        self.assertEqual((r["fields"], r["arm_a"], r["arm_b"], r["class"]), ([], "PASS", "PASS", "empty"))

    def test_e_boundary_exactly_k_passes(self):
        rows = valid_rows()
        for cid in ("at_k_zip_year_sex", "at_k_job", "at_k_year_sex"):
            self.assertEqual((rows[cid]["group_size"], rows[cid]["arm_b"]), (K, "PASS"), cid)

    def test_e_boundary_k_minus_one_fails(self):
        rows = valid_rows()
        for cid in ("below_k_zip_year", "below_k_sex_job"):
            self.assertEqual((rows[cid]["group_size"], rows[cid]["arm_b"], rows[cid]["class"]),
                             (K - 1, "FAIL", "under_k"), cid)

    def test_single_releasable_field_can_be_unique(self):
        r = valid_rows()["unique_single_year"]
        self.assertEqual((r["fields"], r["arm_a"], r["arm_b"], r["group_size"]), (["birth_year"], "PASS", "FAIL", 1))


class Arms(unittest.TestCase):
    def test_arm_a_reads_no_person(self):
        for cid, row in valid_rows().items():
            self.assertEqual(row["arm_a_reads"], [], cid)

    def test_arm_b_reads_the_subject_on_every_non_forbidden_claim(self):
        for cid, row in valid_rows().items():
            if row["class"] != "forbidden_field":
                self.assertIn("person:" + row["subject"], row["arm_b_reads"], cid)

    def test_arm_a_verdict_does_not_depend_on_people(self):
        pop, claims, _ = release_gate.load_case(VALID)
        blank = {pid: {n: pid + n for n in p} for pid, p in pop["people"].items()}
        for claim in claims:
            a1 = release_gate.arm_a(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K)
            a2 = release_gate.arm_a(claim, pop["policy"], release_gate.PeopleView(blank), K)
            self.assertEqual(a1, a2, claim["id"])

    def test_exhaustive_sweep_every_subject_every_releasable_subset(self):
        pop, _, _ = release_gate.load_case(VALID)
        people = list(pop["people"].values())
        checked = 0
        for pid, subject in sorted(pop["people"].items()):
            for r in range(len(RELEASABLE) + 1):
                for names in itertools.combinations(RELEASABLE, r):
                    claim = {"id": "s", "subject": pid, "fields": list(names)}
                    size = brute_group(people, subject, names)
                    a = release_gate.arm_a(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K)
                    b = release_gate.arm_b(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K)
                    self.assertEqual(a, ("PASS", "ok"))
                    self.assertEqual(b[0], "FAIL" if size < K else "PASS", (pid, names))
                    want = "empty" if not names else "unique" if size == 1 else "under_k" if size < K else "k_anonymous"
                    self.assertEqual(release_gate.classify(claim, pop["policy"], pop["people"], K), want)
                    checked += 1
        self.assertEqual(checked, 12 * 16)

    def test_any_forbidden_field_fails_both_arms(self):
        pop, _, _ = release_gate.load_case(VALID)
        for name in ("name", "national_id", "diagnosis"):
            for extra in ((), ("zip",), ("sex", "job")):
                claim = {"id": "s", "subject": "p05", "fields": sorted((name,) + extra)}
                self.assertEqual(release_gate.arm_a(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K)[0], "FAIL")
                self.assertEqual(release_gate.arm_b(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K),
                                 ("FAIL", "forbidden_field"))


class ExactFieldNames(unittest.TestCase):
    """#172 L1: field names match exactly, and an unknown name never counts everyone."""

    def test_case_and_space_variants_deny_unknown_field(self):
        for tag, field in (("unknown_field_name_case", "Name"), ("unknown_field_zip_case", "ZIP"),
                           ("unknown_field_zip_space", "zip ")):
            path = os.path.join(BAD, tag)
            with self.subTest(field=field):
                with open(os.path.join(path, "claims.json"), "rb") as fh:
                    self.assertEqual(json.loads(fh.read())["claims"][0]["fields"], [field])
                try:
                    release_gate.load_case(path)
                except Deny as exc:
                    self.assertEqual(exc.code, "unknown_field")
                else:
                    self.fail("%r was not refused" % field)

    def test_case_and_space_variants_deny_in_process(self):
        for tag in ("unknown_field_name_case", "unknown_field_zip_case", "unknown_field_zip_space"):
            with self.subTest(tag=tag):
                try:
                    rc, out, err = run_main(["--case", os.path.join(BAD, tag)])
                except KeyError as exc:
                    self.fail("%s reached a group count: %r" % (tag, exc))
                self.assertEqual((rc, out, len(err.splitlines())), (2, "", 1))
                self.assertTrue(err.startswith("DENY unknown_field: "), err)

    def test_unknown_name_raises_in_counts(self):
        pop, _, _ = release_gate.load_case(VALID)
        people = pop["people"]
        view = release_gate.PeopleView(people)
        for name in ("Name", "ZIP", "zip ", "email"):
            claim = {"id": "s", "subject": "p01", "fields": [name]}
            with self.subTest(name=name):
                with self.assertRaises(KeyError):
                    view.count_matching(people["p01"], [name])
                with self.assertRaises(KeyError):
                    release_gate.group_size(claim, people)
                with self.assertRaises(KeyError):
                    view.group_values(people["p01"], [name], "diagnosis")

    def test_known_names_still_count(self):
        pop, _, _ = release_gate.load_case(VALID)
        view = release_gate.PeopleView(pop["people"])
        self.assertEqual(view.count_matching(pop["people"]["p05"], ["zip"]), 5)


class ArmC(unittest.TestCase):
    """#172 L2: a measured arm C, l=2 over diagnosis inside the released-field group."""

    def test_constants(self):
        self.assertEqual((release_gate.L_DIVERSITY, release_gate.SENSITIVE), (2, "diagnosis"))

    def test_a_and_b_columns_equal_172_table(self):
        rows = valid_rows()
        self.assertEqual(len(rows), 16)
        self.assertEqual({c: (r["arm_a"], r["arm_b"], r["class"]) for c, r in rows.items()}, DECLARED_172)

    def test_three_asthma_rows_fail_homogeneous(self):
        rows = valid_rows()
        for cid in HOMOGENEOUS:
            r = rows[cid]
            with self.subTest(cid=cid):
                self.assertEqual((r["arm_b"], r["arm_c"], r["arm_c_reason"]), ("PASS", "FAIL", "homogeneous"))
                self.assertEqual(r["distinct_sensitive"], 1)
        self.assertEqual([rows[c]["group_size"] for c in HOMOGENEOUS], [3, 4, 5])

    def test_other_four_b_pass_rows_pass_c(self):
        rows = valid_rows()
        for cid in C_PASS:
            with self.subTest(cid=cid):
                self.assertEqual((rows[cid]["arm_b"], rows[cid]["arm_c"], rows[cid]["arm_c_reason"]),
                                 ("PASS", "PASS", "ok"))
                self.assertGreaterEqual(rows[cid]["distinct_sensitive"], 2)
        self.assertEqual(sorted(c for c, r in rows.items() if r["arm_b"] == "PASS"), sorted(C_PASS + HOMOGENEOUS))

    def test_b_fail_rows_fail_c_with_b_reason(self):
        for cid, r in valid_rows().items():
            if r["arm_b"] == "FAIL":
                with self.subTest(cid=cid):
                    self.assertEqual((r["arm_c"], r["arm_c_reason"]), ("FAIL", r["arm_b_reason"]))

    def test_exhaustive_sweep_against_reference(self):
        pop, _, _ = release_gate.load_case(VALID)
        people = list(pop["people"].values())
        checked = homogeneous = 0
        for pid, subject in sorted(pop["people"].items()):
            for r in range(len(RELEASABLE) + 1):
                for names in itertools.combinations(RELEASABLE, r):
                    group = [p for p in people if all(p[n] == subject[n] for n in names)]
                    kinds = len(set(p["diagnosis"] for p in group))
                    if len(group) < K:
                        want = ("FAIL", "linkable")
                    elif kinds < 2:
                        want = ("FAIL", "homogeneous")
                    else:
                        want = ("PASS", "ok")
                    claim = {"id": "s", "subject": pid, "fields": list(names)}
                    with self.subTest(pid=pid, names=names):
                        self.assertEqual(release_gate.arm_c(claim, pop["policy"],
                                                            release_gate.PeopleView(pop["people"]), K), want)
                        self.assertEqual(release_gate.distinct_sensitive(claim, pop["people"]), kinds)
                    checked += 1
                    homogeneous += want[1] == "homogeneous"
        self.assertEqual(checked, 12 * 16)
        self.assertGreater(homogeneous, 0)

    def test_forbidden_field_fails_c(self):
        pop, _, _ = release_gate.load_case(VALID)
        for name in ("name", "national_id", "diagnosis"):
            claim = {"id": "s", "subject": "p06", "fields": [name]}
            with self.subTest(name=name):
                self.assertEqual(release_gate.arm_c(claim, pop["policy"], release_gate.PeopleView(pop["people"]), K),
                                 ("FAIL", "forbidden_field"))

    def test_no_sensitive_field_fails_closed(self):
        pop, _, _ = release_gate.load_case(VALID)
        claim = {"id": "s", "subject": "p06", "fields": ["sex"]}
        for policy in (dict(pop["policy"], diagnosis="releasable"),
                       {n: v for n, v in pop["policy"].items() if n != "diagnosis"}):
            with self.subTest(policy=sorted(policy.items())):
                self.assertEqual(release_gate.arm_c(claim, policy, release_gate.PeopleView(pop["people"]), K),
                                 ("FAIL", "no_sensitive_field"))

    def test_arm_c_reads_the_subject_and_one_group(self):
        r = valid_rows()["above_k_zip"]
        self.assertEqual(r["arm_c_reads"], ["person:p05", "group:diagnosis:zip"])
        self.assertEqual(valid_rows()["leak_name"]["arm_c_reads"], [])

    def test_arm_c_only_mismatch_is_caught(self):
        _, _, declared = release_gate.load_case(os.path.join(MISMATCH, "arm_c_swap"))
        self.assertEqual([c for c in DECLARED if declared[c] != DECLARED[c]], ["at_k_zip_year_sex"])
        self.assertEqual(declared["at_k_zip_year_sex"][:3], DECLARED["at_k_zip_year_sex"][:3])
        rc, out, err = run_main(["--case", os.path.join(MISMATCH, "arm_c_swap")])
        self.assertEqual((rc, err), (1, ""))
        self.assertIn("- differs: at_k_zip_year_sex: observed PASS/PASS/k_anonymous/FAIL, "
                      "declared PASS/PASS/k_anonymous/PASS\n", out)

    def test_printed_counts(self):
        out = run_main(["--case", VALID])[1]
        self.assertIn("- arm A PASS: 13, arm B PASS: 7, arm C PASS: 4\n", out)
        self.assertIn("| above_k_zip | p05 | zip | 5 | 1 | PASS | PASS (ok) | FAIL (homogeneous) | k_anonymous |\n", out)


class Gate(unittest.TestCase):
    def test_mismatch_fixtures_exit_one(self):
        for name in ("arm_c_swap", "class_swap", "missing_row", "row_swap"):
            rc, out, err = run_main(["--case", os.path.join(MISMATCH, name)])
            self.assertEqual((rc, err), (1, ""), name)
            self.assertIn("- gate: FAIL\n", out)
            self.assertIn("- differs: ", out)

    def test_row_swap_has_equal_pass_counts_and_still_fails(self):
        _, _, declared = release_gate.load_case(os.path.join(MISMATCH, "row_swap"))
        self.assertEqual(release_gate.pass_counts(declared), release_gate.pass_counts(DECLARED))
        self.assertEqual(run_main(["--case", os.path.join(MISMATCH, "row_swap")])[0], 1)

    def test_class_swap_differs_only_in_class(self):
        _, _, declared = release_gate.load_case(os.path.join(MISMATCH, "class_swap"))
        diff = [c for c in DECLARED if declared[c] != DECLARED[c]]
        self.assertEqual(diff, ["at_k_job"])
        self.assertEqual(declared["at_k_job"][:2], DECLARED["at_k_job"][:2])
        self.assertEqual(run_main(["--case", os.path.join(MISMATCH, "class_swap")])[0], 1)

    def test_missing_row_is_a_difference(self):
        diffs = release_gate.compare_tables(DECLARED, {c: v for c, v in DECLARED.items() if c != "at_k_job"})
        self.assertEqual(diffs, ["at_k_job: observed but not declared"])
        diffs = release_gate.compare_tables({c: v for c, v in DECLARED.items() if c != "at_k_job"}, DECLARED)
        self.assertEqual(diffs, ["at_k_job: declared but not observed"])


class FailClosed(unittest.TestCase):
    def test_bad_fixture_list_is_complete(self):
        self.assertEqual(sorted(os.listdir(BAD)), sorted(BAD_CODES))

    def test_every_bad_fixture_denies_with_its_code(self):
        for name, code in sorted(BAD_CODES.items()):
            rc, out, err = run_main(["--case", os.path.join(BAD, name)])
            self.assertEqual(rc, 2, name)
            self.assertEqual(out, "", name)
            self.assertEqual(len(err.splitlines()), 1, name)
            self.assertTrue(err.startswith("DENY %s: " % code), (name, err))
            self.assertRegex(err, STDERR_RE)

    def test_unknown_field_is_deny_not_pass(self):
        rc, out, err = run_main(["--case", os.path.join(BAD, "unknown_field")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY unknown_field: "))

    def test_malformed_fields_is_deny_not_empty_release(self):
        for name in ("fields_not_list", "fields_string"):
            rc, out, err = run_main(["--case", os.path.join(BAD, name)])
            self.assertEqual((rc, out), (2, ""), name)
            self.assertTrue(err.startswith("DENY bad_type: "), name)

    def test_pin_mismatch_has_same_size(self):
        with open(os.path.join(BAD, "pin_mismatch", "pins.txt"), encoding="ascii") as fh:
            pins = dict((l.split("  ")[2], int(l.split("  ")[1])) for l in fh.read().splitlines())
        self.assertEqual(os.path.getsize(os.path.join(BAD, "pin_mismatch", "claims.json")), pins["claims.json"])
        self.assertEqual(run_main(["--case", os.path.join(BAD, "pin_mismatch")])[0], 2)

    def test_raw_byte_fixtures_hold_their_bytes(self):
        def raw(name):
            with open(os.path.join(BAD, name, "claims.json"), "rb") as fh:
                return fh.read()
        self.assertTrue(raw("bad_bom").startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", raw("bad_cr"))
        self.assertIn(b"\xff", raw("bad_encoding"))

    def test_script_denies_through_a_real_process(self):
        proc = run_script(["--case", os.path.join(BAD, "bad_cr")])
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertTrue(proc.stderr.startswith("DENY bad_cr: "))

    def test_usage_and_missing_case(self):
        self.assertEqual(run_main([])[0], 2)
        self.assertTrue(run_main(["--case"])[2].startswith("DENY usage: "))
        self.assertTrue(run_main(["--case", os.path.join(HERE, "no-such-case")])[2].startswith("DENY missing_case: "))

    def test_k_bounds(self):
        pop, _ = valid_objects()
        for k, code in ((2, None), (12, None), (1, "bad_k"), (13, "bad_k"), (0, "bad_k"),
                        (True, "bad_type"), (False, "bad_type"), (3.0, "bad_type"), (None, "bad_type")):
            p = copy.deepcopy(pop)
            p["k"] = k
            self.assertEqual(load_tmp_code(p), code, k)

    def test_people_cap_at_and_over(self):
        pop, _ = valid_objects()
        base = pop["people"][0]
        for n, code in ((64, None), (65, "too_many")):
            p = copy.deepcopy(pop)
            p["people"] = [dict(base, id="q%02d" % i) for i in range(n - 1)] + [dict(base, id="p01")]
            self.assertEqual(load_tmp_code(p), code, n)

    def test_claim_cap_at_and_over(self):
        pop, _ = valid_objects()
        for n, code in ((32, None), (33, "too_many")):
            claims = {"claims": [{"id": "c%02d" % i, "subject": "p01", "fields": ["zip"]} for i in range(n)]}
            self.assertEqual(load_tmp_code(pop, claims), code, n)

    def test_depth_cap_at_and_over(self):
        self.assertEqual(release_gate.json_depth("[" * 8 + "]" * 8), 8)
        with self.assertRaises(Deny) as ctx:
            release_gate.json_depth("[" * 9 + "]" * 9)
        self.assertEqual(ctx.exception.code, "too_deep")

    def test_very_deep_input_is_too_deep_not_recursion(self):
        with self.assertRaises(Deny) as ctx:
            release_gate.parse_json_bytes(b"[" * 200000 + b"]" * 200000, "claims.json")
        self.assertEqual(ctx.exception.code, "too_deep")

    def test_size_cap_at_and_over(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "claims.json")
            for n, code in ((65536, None), (65537, "too_large")):
                with open(path, "wb") as fh:
                    fh.write(b" " * n)
                try:
                    release_gate.read_capped(path, "claims.json")
                    got = None
                except Deny as exc:
                    got = exc.code
                self.assertEqual(got, code, n)

    def test_bom_cr_and_bad_bytes_in_population(self):
        pop, _ = valid_objects()
        good = json.dumps(pop).encode()
        for data, code in ((b"\xef\xbb\xbf" + good, "bad_bom"), (good.replace(b", ", b",\r\n", 1), "bad_cr"),
                           (good.replace(b"13001", b"1300\xff", 1), "bad_encoding")):
            self.assertEqual(load_tmp_code(pop, raw={"population.json": data}), code)

    def test_timeout_config_is_deny(self):
        self.assertEqual(release_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertIn(release_gate.ON_EXPIRY, release_gate.ON_EXPIRY_SET)
        self.assertNotIn("PASS", release_gate.ON_EXPIRY_SET)

    def test_bad_on_expiry_is_refused(self):
        saved = release_gate.ON_EXPIRY
        release_gate.ON_EXPIRY = "PASS"
        try:
            rc, out, err = run_main(["--case", VALID])
        finally:
            release_gate.ON_EXPIRY = saved
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY bad_config: "))


class MutantRunner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        verdict = mutants.classify(None, "", True, "m")
        self.assertEqual(verdict, "TIMEOUT")
        self.assertFalse(mutants.is_killed(verdict))

    def test_crash_is_not_a_kill(self):
        verdict = mutants.classify(mutants.LOAD_FAILED, "", False, "m")
        self.assertEqual(verdict, "CRASH")
        self.assertFalse(mutants.is_killed(verdict))

    def test_missing_load_marker_is_a_crash(self):
        self.assertEqual(mutants.classify(0, '{"failures": 3, "errors": 0}\n', False, "m"), "CRASH")

    def test_errors_only_is_a_crash(self):
        self.assertEqual(mutants.classify(1, 'LOAD-MARKER m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")

    def test_failure_after_marker_is_a_kill(self):
        verdict = mutants.classify(1, 'LOAD-MARKER m\n{"failures": 1, "errors": 0}\n', False, "m")
        self.assertTrue(mutants.is_killed(verdict))
        self.assertEqual(mutants.classify(0, 'LOAD-MARKER m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")

    def test_required_mutants_are_listed_once(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for name in ("b_single_field_only", "k_off_by_one", "a_checks_composition", "unknown_field_passes",
                     "malformed_passes", "table_compare_counts_only", "pin_check_off",
                     "timeout_counts_as_kill", "crash_counts_as_kill"):
            self.assertIn(name, mutants.REQUIRED)
            self.assertIn(name, names)


class Package(unittest.TestCase):
    def test_demo_twice_is_identical_and_equals_verdicts_md(self):
        first = run_script([], "demo.py")
        second = run_script([], "demo.py")
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertEqual(hashlib.sha256(first.stdout.encode()).hexdigest(),
                         hashlib.sha256(second.stdout.encode()).hexdigest())
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(first.stdout, fh.read())

    def test_demo_json_matches_table(self):
        proc = run_script(["--json"], "demo.py")
        self.assertEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertEqual(data["k"], K)
        self.assertEqual({r["claim"]: (r["arm_a"], r["arm_b"], r["class"], r["arm_c"]) for r in data["rows"]}, DECLARED)
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})

    def test_sha256sums_cover_every_other_file(self):
        listed = {}
        with open(os.path.join(HERE, "SHA256SUMS"), encoding="ascii") as fh:
            for line in fh.read().splitlines():
                sha, name = line.split("  ", 1)
                listed[name] = sha
        found = []
        for root, dirs, files in os.walk(HERE):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), HERE).replace(os.sep, "/")
                if rel != "SHA256SUMS":
                    found.append(rel)
        self.assertEqual(sorted(listed), sorted(found))
        for name, sha in listed.items():
            with open(os.path.join(HERE, name), "rb") as fh:
                self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), sha, name)

    def test_no_compiled_files(self):
        for root, dirs, files in os.walk(HERE):
            self.assertNotIn("__pycache__", dirs)
            for f in files:
                self.assertFalse(f.endswith((".pyc", ".pyo")), f)


if __name__ == "__main__":
    unittest.main()
