"""Tests for axis_gate (stdlib unittest). Run: python3 -B -m unittest test_axis_gate"""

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

import axis_gate
import mutants
from axis_gate import Deny

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")
BAD = os.path.join(FIX, "bad")
MISMATCH = os.path.join(FIX, "mismatch")
LINT = os.path.join(FIX, "lint")
STDERR_RE = re.compile(r"^DENY [a-z_]+: \S")

# The pinned source lists, written out here independently of axis_gate.
SOURCE_V1 = ["reactivity", "compliance", "sociality", "resilience"]
SOURCE_V2 = ["reactivity", "accommodation", "deliberation", "attending", "verbosity", "stability"]
SOURCE_CORE5 = ["reactivity", "accommodation", "attending", "verbosity", "stability"]
SOURCE_POLES = {
    "reactivity": ("anchored", "fluid"), "compliance": ("independent", "guided"),
    "sociality": ("solitary", "social"), "resilience": ("brittle", "tough"),
    "accommodation": ("steadfast", "accommodating"), "deliberation": ("instinctive", "deliberative"),
    "attending": ("task-first", "person-first"), "verbosity": ("terse", "expansive"),
    "stability": ("steady", "variable"),
}

DECLARED = {
    "fixture-slm-a": ("v1", "complete_v1", "-", "-"),
    "fixture-cloud-a [gitc]": ("v1", "complete_v1", "-", "-"),
    "fixture-cloud-b [gitc]": ("v2", "complete_v2", "-", "deliberation_omitted"),
    "fixture-cloud-c [codex-cli]": ("v2", "complete_v2", "-", "-"),
    "fixture-cloud-c [cursor]": ("v2", "complete_v2", "complete_v1", "-"),
    "fixture-archive-a [bare-byok]": ("v2", "complete_v2", "-", "deliberation_omitted"),
    "fixture-neutral-a [agy-cli]": ("v2", "complete_v2", "-", "-"),
    "four-axes-as-v2 [gitc]": ("v2", "v1_set_labeled_v2", "-", "deliberation_omitted"),
    "v2-no-attending [gitc]": ("v2", "missing_axis", "-", "-"),
    "v2-with-compliance [gitc]": ("v2", "wrong_generation_axis", "-", "deliberation_omitted"),
    "v2-view-has-verbosity [cursor]": ("v2", "complete_v2", "wrong_generation_axis", "-"),
    "unlabelled-v2-axes [gitc]": ("v1", "wrong_generation_axis", "-", "-"),
    "v2-capitulation [grok-cli]": ("v2", "retired_axis", "-", "deliberation_omitted"),
    "v2-reactivity-only [gitc]": ("v2", "missing_axis", "-", "deliberation_omitted"),
    "v1-reactivity-only": ("v1", "missing_axis", "-", "-"),
    "v2-compliance-no-attending [muse-cli]": ("v2", "wrong_generation_axis", "-", "deliberation_omitted"),
    "v1-capitulation": ("v1", "retired_axis", "-", "-"),
}

BAD_CODES = {
    "arm_n_bool": "bad_type", "axes_v1_on_unlabelled": "bad_field", "axis_capitalised": "unknown_axis",
    "axis_trailing_space": "unknown_axis", "axis_unknown": "unknown_axis",
    "axis_unknown_v1_view": "unknown_axis", "bad_bom": "bad_bom", "bad_cr": "bad_cr",
    "bad_encoding": "bad_encoding", "bad_json": "bad_json", "bad_pins_line": "bad_pins",
    "card_no_axes": "bad_field", "card_no_model": "bad_field", "catalog_not_object": "bad_type",
    "catalog_pole_not_list": "bad_type", "declared_class": "bad_declared",
    "declared_duplicate_row": "duplicate_id", "declared_extra_field": "bad_field",
    "declared_info": "bad_declared", "declared_label": "bad_declared", "duplicate_card": "duplicate_id",
    "duplicate_key": "duplicate_key", "empty_axes": "empty_axes", "empty_axes_v1": "empty_axes",
    "generation_field": "bad_field", "label_null": "bad_label", "label_number": "bad_label",
    "label_upper": "bad_label", "label_v1_string": "bad_label", "label_v3": "bad_label",
    "missing_file": "missing_file", "model_not_string": "bad_id", "model_padded": "bad_id",
    "models_empty": "bad_field", "n_ref_zero": "bad_type", "nan_constant": "bad_json",
    "no_pins": "unpinned", "pin_mismatch": "pin_mismatch", "pin_missing": "unpinned",
    "pole_case": "bad_pole", "pole_not_string": "bad_type", "pole_off_axis": "bad_pole",
    "pole_other_generation": "bad_pole", "score_bool": "bad_type", "score_string": "bad_type",
    "single_model_arm_int": "bad_type", "size_b_string": "bad_type", "size_mismatch": "pin_mismatch",
    "too_deep": "too_deep", "too_large": "too_large", "too_many_axes": "too_many",
    "too_many_cards": "too_many", "top_extra_field": "bad_field", "top_no_models": "bad_field",
    "value_extra_key": "bad_value", "value_missing_z": "bad_value", "value_pole_string": "bad_type",
    "z_null": "bad_type",
}

MISMATCH_NAMES = ("catalog_casefold", "catalog_no_deliberation", "catalog_order", "catalog_pole",
                  "catalog_v1_as_v2", "class_swap", "info_dropped", "label_swap", "missing_row",
                  "row_swap", "view_swap")
CATALOG_MISMATCH = {"catalog_casefold": "axes", "catalog_no_deliberation": "axes_v2",
                    "catalog_order": "axes_v2", "catalog_pole": "axes", "catalog_v1_as_v2": "axes_v2"}


def run_main(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = axis_gate.main(args)
    return rc, out.getvalue(), err.getvalue()


def run_child(args):
    """A child python3 -B; a timeout is on_expiry DENY and fails the test, never a pass."""
    try:
        return subprocess.run([sys.executable, "-B"] + args, capture_output=True, text=True, cwd=HERE,
                              timeout=axis_gate.TIMEOUT["seconds"])
    except subprocess.TimeoutExpired:
        raise AssertionError("child timed out; on_expiry=%s" % axis_gate.TIMEOUT["on_expiry"])


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def val(pole="neutral", score=0.5, z=0.0):
    return {"score": score, "z": z, "pole": pole}


def full(names):
    return {n: val() for n in names}


def base_profiles(cards):
    return {"cohort": "test cohort", "axes": {n: list(SOURCE_POLES[n]) for n in SOURCE_V1},
            "axes_v2": {n: list(SOURCE_POLES[n]) for n in SOURCE_V2}, "models": cards}


def write_dir(root, files):
    blobs = {}
    for name, obj in files.items():
        data = obj if isinstance(obj, bytes) else (json.dumps(obj, indent=1) + "\n").encode("utf-8")
        blobs[name] = data
        with open(os.path.join(root, name), "wb") as fh:
            fh.write(data)
    pins = "".join("%s  %d  %s\n" % (hashlib.sha256(blobs[n]).hexdigest(), len(blobs[n]), n) for n in sorted(blobs))
    with open(os.path.join(root, "pins.txt"), "w", encoding="ascii") as fh:
        fh.write(pins)


def lint_obj(obj_or_bytes):
    with tempfile.TemporaryDirectory() as d:
        write_dir(d, {"profiles.json": obj_or_bytes})
        return run_main(["--lint", d])


def table_from(stdout):
    rows = {}
    for line in stdout.splitlines():
        if line.startswith("| ") and not line.startswith("| card "):
            cells = [c.strip() for c in line.strip("|").split("|")]
            label = "v1" if cells[1] == "v1 (no label)" else cells[1]
            rows[cells[0]] = (label, cells[2], cells[3], cells[4])
    return rows


class PinnedCatalogs(unittest.TestCase):
    def test_v1_list_matches_source(self):
        self.assertEqual([n for n, _ in axis_gate.PIN_V1], SOURCE_V1)

    def test_v2_list_matches_source(self):
        self.assertEqual([n for n, _ in axis_gate.PIN_V2], SOURCE_V2)

    def test_core5_matches_renderer_list(self):
        self.assertEqual(axis_gate.CORE5_SET, frozenset(SOURCE_CORE5))
        self.assertEqual(axis_gate.REQUIRED["v2"], frozenset(SOURCE_CORE5))
        self.assertEqual(axis_gate.REQUIRED["v1"], frozenset(SOURCE_V1))
        self.assertEqual(axis_gate.OPTIONAL_V2, frozenset(["deliberation"]))

    def test_poles_match_source(self):
        for name, poles in axis_gate.PIN_V1 + axis_gate.PIN_V2:
            self.assertEqual(poles, SOURCE_POLES[name])

    def test_shared_and_retired(self):
        self.assertEqual(axis_gate.V1_SET & axis_gate.V2_SET, frozenset(["reactivity"]))
        self.assertEqual(axis_gate.RETIRED, frozenset(["capitulation"]))
        self.assertEqual(axis_gate.SOURCE_PIN, "20921c9feaef587fe0925cfb54bfc70c22cfaa44")

    def test_fixture_catalogs_match_pin(self):
        p = load_json(os.path.join(VALID, "profiles.json"))
        self.assertEqual(list(p["axes"]), SOURCE_V1)
        self.assertEqual(list(p["axes_v2"]), SOURCE_V2)

    def test_timeout_declared(self):
        self.assertEqual(axis_gate.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.assertIn(axis_gate.ON_EXPIRY, axis_gate.ON_EXPIRY_SET)


class ValidTable(unittest.TestCase):
    def test_valid_case_passes(self):
        rc, out, err = run_main(["--case", VALID])
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("- gate: PASS", out)
        self.assertIn("- catalogs: match the pin", out)

    def test_observed_table_equals_planted(self):
        rc, out, _ = run_main(["--case", VALID])
        self.assertEqual(table_from(out), DECLARED)

    def test_at_least_twelve_cards(self):
        p = load_json(os.path.join(VALID, "profiles.json"))
        self.assertGreaterEqual(len(p["models"]), 12)
        self.assertEqual(len(p["models"]), len(DECLARED))

    def test_real_shape_in_fixture(self):
        p = load_json(os.path.join(VALID, "profiles.json"))
        labels = [c.get("mti") for c in p["models"]]
        self.assertIn(None, labels)
        self.assertIn("v2", labels)
        shapes = {tuple(sorted(v)) for c in p["models"] for v in c["axes"].values()}
        self.assertEqual(shapes, {("pole", "score", "z"), ("n_ref", "pole", "raw", "score")})
        poles = {v["pole"] for c in p["models"] for v in c["axes"].values()}
        self.assertIn("neutral", poles)
        self.assertTrue(any("axes_v1" in c for c in p["models"]))
        self.assertTrue(all(k == k.lower() for c in p["models"] for k in c["axes"]))

    def test_declared_file_equals_test_table(self):
        table = axis_gate.parse_declared(load_json(os.path.join(VALID, "declared.json")))
        self.assertEqual(table, DECLARED)

    def test_json_output(self):
        rc, out, _ = run_main(["--case", VALID, "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["gate"], "PASS")
        self.assertEqual(data["catalog_drift"], [])
        self.assertEqual(data["timeout"], {"seconds": 300, "on_expiry": "DENY"})
        self.assertEqual(len(data["rows"]), len(DECLARED))


class Classes(unittest.TestCase):
    def cls(self, names, gen, label):
        return axis_gate.classify_view(frozenset(names), gen, label)

    def test_v1_set_labeled_v2(self):
        self.assertEqual(self.cls(SOURCE_V1, "v2", "v2"), "v1_set_labeled_v2")

    def test_v1_set_unlabelled_is_complete(self):
        self.assertEqual(self.cls(SOURCE_V1, "v1", "v1"), "complete_v1")

    def test_precedence_on_four_axes(self):
        hits = axis_gate.matched_classes(frozenset(SOURCE_V1), "v2", "v2")
        self.assertEqual(hits, {"v1_set_labeled_v2", "wrong_generation_axis", "missing_axis"})
        self.assertEqual(axis_gate.PRECEDENCE,
                         ("retired_axis", "v1_set_labeled_v2", "wrong_generation_axis", "missing_axis"))

    def test_wrong_generation_before_missing(self):
        names = ["reactivity", "accommodation", "verbosity", "stability", "compliance"]
        self.assertEqual(self.cls(names, "v2", "v2"), "wrong_generation_axis")

    def test_retired_before_everything(self):
        self.assertEqual(self.cls(SOURCE_CORE5 + ["capitulation"], "v2", "v2"), "retired_axis")
        self.assertEqual(self.cls(SOURCE_V1 + ["capitulation"], "v1", "v1"), "retired_axis")
        self.assertEqual(self.cls(["capitulation", "compliance"], "v2", "v2"), "retired_axis")

    def test_core5_complete_without_deliberation(self):
        self.assertEqual(self.cls(SOURCE_CORE5, "v2", "v2"), "complete_v2")
        self.assertEqual(self.cls(SOURCE_V2, "v2", "v2"), "complete_v2")

    def test_each_core_axis_required(self):
        for ax in SOURCE_CORE5:
            names = [n for n in SOURCE_V2 if n != ax]
            want = "missing_axis"
            self.assertEqual(self.cls(names, "v2", "v2"), want, ax)

    def test_each_v1_axis_required(self):
        for ax in SOURCE_V1:
            self.assertEqual(self.cls([n for n in SOURCE_V1 if n != ax], "v1", "v1"), "missing_axis", ax)

    def test_reactivity_never_wrong_generation(self):
        for gen in ("v1", "v2"):
            hits = axis_gate.matched_classes(frozenset(["reactivity"]), gen, gen)
            self.assertNotIn("wrong_generation_axis", hits)
            self.assertEqual(self.cls(["reactivity"], gen, gen), "missing_axis")

    def test_each_v1_only_name_on_v2(self):
        for ax in ("compliance", "sociality", "resilience"):
            self.assertEqual(self.cls(SOURCE_V2 + [ax], "v2", "v2"), "wrong_generation_axis", ax)

    def test_each_v2_only_name_on_v1(self):
        for ax in ("accommodation", "deliberation", "attending", "verbosity", "stability"):
            self.assertEqual(self.cls(SOURCE_V1 + [ax], "v1", "v1"), "wrong_generation_axis", ax)

    def test_v1_view_never_v1_set_labeled_v2(self):
        self.assertEqual(self.cls(SOURCE_V1, "v1", "v2"), "complete_v1")


class CardParsing(unittest.TestCase):
    def card(self, **kv):
        c = {"model": "m", "axes": full(SOURCE_V1)}
        c.update(kv)
        return c

    def test_absent_label_is_v1(self):
        c = axis_gate.parse_card(self.card(), 0)
        self.assertEqual(c["label"], "v1")
        rows = axis_gate.evaluate([c])
        self.assertEqual(rows[0]["axes"], "complete_v1")

    def test_absent_label_with_v1_set_is_not_flagged(self):
        rc, out, _ = lint_obj(base_profiles([self.card()]))
        self.assertEqual(rc, 0)
        self.assertIn("| m | v1 (no label) | complete_v1 | - | - |", out)

    def test_v2_label_with_v1_set_fails_lint(self):
        rc, out, _ = lint_obj(base_profiles([self.card(mti="v2")]))
        self.assertEqual(rc, 1)
        self.assertIn("| m | v2 | v1_set_labeled_v2 |", out)
        self.assertIn("- violations: 1", out)

    def test_unknown_labels_deny(self):
        for bad in ("v3", "v1", "V2", " v2", "", None, 2, True, ["v2"]):
            with self.assertRaises(Deny) as ctx:
                axis_gate.parse_card(self.card(mti=bad), 0)
            self.assertEqual(ctx.exception.code, "bad_label", repr(bad))

    def test_casefold_and_trim_deny(self):
        for key in ("Reactivity", "REACTIVITY", "reactivity ", " reactivity", "re\u0430ctivity"):
            axes = full(["compliance", "sociality", "resilience"])
            axes[key] = val()
            with self.assertRaises(Deny) as ctx:
                axis_gate.parse_card(self.card(axes=axes), 0)
            self.assertEqual(ctx.exception.code, "unknown_axis", key)

    def test_neutral_valid_on_every_axis(self):
        c = axis_gate.parse_card(self.card(mti="v2", axes=full(SOURCE_V2), axes_v1=full(SOURCE_V1)), 0)
        self.assertEqual(axis_gate.evaluate([c])[0]["axes"], "complete_v2")

    def test_each_pinned_pole_valid(self):
        for gen, names in (("v1", SOURCE_V1), ("v2", SOURCE_V2)):
            for n in names:
                for p in SOURCE_POLES[n]:
                    self.assertTrue(axis_gate.pole_ok(p, n, gen), (gen, n, p))

    def test_poles_not_pooled(self):
        self.assertFalse(axis_gate.pole_ok("social", "attending", "v2"))
        self.assertFalse(axis_gate.pole_ok("steadfast", "compliance", "v1"))
        self.assertFalse(axis_gate.pole_ok("fluid", "stability", "v2"))
        self.assertFalse(axis_gate.pole_ok("Neutral", "reactivity", "v1"))

    def test_axes_v1_view_is_read(self):
        c = axis_gate.parse_card(self.card(mti="v2", axes=full(SOURCE_V2),
                                           axes_v1=full(["reactivity", "compliance", "sociality", "verbosity"])), 0)
        row = axis_gate.evaluate([c])[0]
        self.assertEqual((row["axes"], row["axes_v1"]), ("complete_v2", "wrong_generation_axis"))
        self.assertTrue(axis_gate.is_violation(row))

    def test_axes_v1_missing_axis(self):
        c = axis_gate.parse_card(self.card(mti="v2", axes=full(SOURCE_V2), axes_v1=full(SOURCE_V1[:3])), 0)
        self.assertEqual(axis_gate.evaluate([c])[0]["axes_v1"], "missing_axis")

    def test_axes_v1_needs_v2_label(self):
        with self.assertRaises(Deny) as ctx:
            axis_gate.parse_card(self.card(axes_v1=full(SOURCE_V1)), 0)
        self.assertEqual(ctx.exception.code, "bad_field")

    def test_archive_shape_accepted(self):
        axes = {n: {"raw": 0.1, "score": 0.2, "n_ref": 5, "pole": "neutral"} for n in SOURCE_CORE5}
        c = axis_gate.parse_card(self.card(mti="v2", axes=axes, scale="archive", arm_n=2, ref_n=5,
                                           single_model_arm=True, arm="bare-byok"), 0)
        self.assertEqual(axis_gate.evaluate([c])[0]["axes"], "complete_v2")

    def test_generation_field_refused(self):
        with self.assertRaises(Deny) as ctx:
            axis_gate.parse_card(self.card(generation="v2"), 0)
        self.assertEqual(ctx.exception.code, "bad_field")

    def test_same_model_two_arms(self):
        cards = [self.card(arm="cursor"), self.card(arm="grok-cli"), self.card()]
        doc, parsed = axis_gate.parse_profiles(base_profiles(cards))
        self.assertEqual([c["key"] for c in parsed], ["m [cursor]", "m [grok-cli]", "m"])
        with self.assertRaises(Deny) as ctx:
            axis_gate.parse_profiles(base_profiles([self.card(arm="x"), self.card(arm="x")]))
        self.assertEqual(ctx.exception.code, "duplicate_id")

    def test_info_only_for_v2_without_deliberation(self):
        rows = axis_gate.evaluate([axis_gate.parse_card(self.card(mti="v2", axes=full(SOURCE_CORE5)), 0),
                                   axis_gate.parse_card(self.card(mti="v2", axes=full(SOURCE_V2)), 0),
                                   axis_gate.parse_card(self.card(), 0)])
        self.assertEqual([r["info"] for r in rows], [("deliberation_omitted",), (), ()])
        self.assertFalse(axis_gate.is_violation(rows[0]))


class CatalogDrift(unittest.TestCase):
    def test_pinned_catalog_no_drift(self):
        doc, _ = axis_gate.parse_profiles(base_profiles([{"model": "m", "axes": full(SOURCE_V1)}]))
        self.assertEqual(axis_gate.catalog_drift(doc), [])

    def test_each_mismatch_catalog_fixture(self):
        for name, key in CATALOG_MISMATCH.items():
            rc, out, err = run_main(["--case", os.path.join(MISMATCH, name)])
            self.assertEqual((rc, err), (1, ""), name)
            self.assertIn("- catalogs: FAIL catalog_drift (%s)" % key, out, name)
            self.assertNotIn("- differs:", out, name)

    def test_drift_fails_lint(self):
        p = base_profiles([{"model": "m", "axes": full(SOURCE_V1)}])
        p["axes_v2"] = dict(reversed(list(p["axes_v2"].items())))
        rc, out, _ = lint_obj(p)
        self.assertEqual(rc, 1)
        self.assertIn("catalog_drift (axes_v2)", out)

    def test_drifted_file_cannot_redefine_axes(self):
        p = base_profiles([{"model": "m", "mti": "v2", "axes": full(SOURCE_V1)}])
        p["axes_v2"] = {n: list(SOURCE_POLES[n]) for n in SOURCE_V1}
        rc, out, _ = lint_obj(p)
        self.assertEqual(rc, 1)
        self.assertIn("v1_set_labeled_v2", out)


class Gate(unittest.TestCase):
    def test_each_mismatch_exits_1(self):
        found = sorted(os.listdir(MISMATCH))
        self.assertEqual(found, sorted(MISMATCH_NAMES))
        for name in found:
            rc, out, err = run_main(["--case", os.path.join(MISMATCH, name)])
            self.assertEqual((rc, err), (1, ""), name)
            self.assertIn("- gate: FAIL", out, name)

    def test_row_swap_same_counts_still_fails(self):
        d = os.path.join(MISMATCH, "row_swap")
        declared = axis_gate.parse_declared(load_json(os.path.join(d, "declared.json")))
        self.assertEqual(axis_gate.class_counts(declared), axis_gate.class_counts(DECLARED))
        rc, out, _ = run_main(["--case", d])
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("- differs:"), 2)

    def test_missing_row_fails(self):
        rc, out, _ = run_main(["--case", os.path.join(MISMATCH, "missing_row")])
        self.assertEqual(rc, 1)
        self.assertIn("observed but not declared", out)

    def test_compare_tables_extra_declared(self):
        extra = dict(DECLARED)
        extra["ghost"] = ("v1", "complete_v1", "-", "-")
        diffs = axis_gate.compare_tables(DECLARED, extra)
        self.assertEqual(diffs, ["ghost: declared but not observed"])

    def test_info_column_compared(self):
        rc, out, _ = run_main(["--case", os.path.join(MISMATCH, "info_dropped")])
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("- differs:"), 1)

    def test_lint_clean_and_dirty(self):
        rc, out, _ = run_main(["--lint", os.path.join(LINT, "clean")])
        self.assertEqual(rc, 0)
        self.assertIn("- violations: 0", out)
        rc, out, _ = run_main(["--lint", os.path.join(LINT, "dirty")])
        self.assertEqual(rc, 1)
        self.assertIn("- violations: 10", out)


class Refusals(unittest.TestCase):
    def test_each_bad_fixture(self):
        found = sorted(os.listdir(BAD))
        self.assertEqual(found, sorted(BAD_CODES))
        for name in found:
            rc, out, err = run_main(["--case", os.path.join(BAD, name)])
            self.assertEqual(rc, 2, name)
            self.assertEqual(out, "", name)
            self.assertEqual(len(err.splitlines()), 1, name)
            self.assertRegex(err, STDERR_RE)
            self.assertTrue(err.startswith("DENY %s: " % BAD_CODES[name]), (name, err))

    def test_pin_hash_checked_at_same_size(self):
        d = os.path.join(BAD, "pin_mismatch")
        with open(os.path.join(d, "profiles.json"), "rb") as fh:
            size = len(fh.read())
        with open(os.path.join(d, "pins.txt"), encoding="ascii") as fh:
            pinned = [l for l in fh.read().splitlines() if l.endswith("profiles.json")][0]
        self.assertEqual(int(pinned.split("  ")[1]), size)

    def test_usage_and_missing_case(self):
        self.assertEqual(run_main([])[0], 2)
        self.assertEqual(run_main(["--case"])[0], 2)
        rc, out, err = run_main(["--case", os.path.join(FIX, "nope")])
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("DENY missing_case: "))

    def test_lint_refuses_declared_pin(self):
        with tempfile.TemporaryDirectory() as d:
            write_dir(d, {"profiles.json": base_profiles([{"model": "m", "axes": full(SOURCE_V1)}]),
                          "declared.json": {"declared": []}})
            rc, _, err = run_main(["--lint", d])
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("DENY bad_pins: "))


class Caps(unittest.TestCase):
    def padded(self, size):
        body = (json.dumps(base_profiles([{"model": "m", "axes": full(SOURCE_V1)}])) + "\n").encode()
        return body[:-2] + b" " * (size - len(body)) + b"}\n"

    def test_real_file_size_clears_cap(self):
        self.assertGreaterEqual(axis_gate.MAX_FILE_BYTES, 77663)
        data = self.padded(77663)
        self.assertEqual(len(data), 77663)
        self.assertEqual(lint_obj(data)[0], 0)

    def test_size_cap_edge(self):
        self.assertEqual(lint_obj(self.padded(axis_gate.MAX_FILE_BYTES))[0], 0)
        rc, _, err = lint_obj(self.padded(axis_gate.MAX_FILE_BYTES + 1))
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("DENY too_large: "))

    def test_depth_cap_edge(self):
        self.assertEqual(axis_gate.json_depth("[" * 8 + "]" * 8), 8)
        with self.assertRaises(Deny) as ctx:
            axis_gate.json_depth("[" * 9 + "]" * 9)
        self.assertEqual(ctx.exception.code, "too_deep")
        with self.assertRaises(Deny):
            axis_gate.json_depth("[" * 200000)

    def test_depth_scan_ignores_strings(self):
        self.assertEqual(axis_gate.json_depth('{"a": "[[[[[[[[[[[[\\"{{{{"}'), 1)

    def test_card_cap_edge(self):
        cards = [{"model": "m%03d" % i, "axes": full(SOURCE_V1)} for i in range(axis_gate.MAX_CARDS)]
        self.assertEqual(len(axis_gate.parse_profiles(base_profiles(cards))[1]), 128)
        cards.append({"model": "extra", "axes": full(SOURCE_V1)})
        with self.assertRaises(Deny) as ctx:
            axis_gate.parse_profiles(base_profiles(cards))
        self.assertEqual(ctx.exception.code, "too_many")

    def test_axes_cap(self):
        self.assertEqual(axis_gate.MAX_AXES_PER_VIEW, 16)


class Determinism(unittest.TestCase):
    def test_demo_twice_equals_verdicts(self):
        a = run_child(["demo.py"])
        b = run_child(["demo.py"])
        self.assertEqual(a.returncode, 0)
        self.assertEqual(a.stdout, b.stdout)
        with open(os.path.join(HERE, "verdicts.md"), encoding="utf-8") as fh:
            self.assertEqual(a.stdout, fh.read())

    def test_cli_child_exit_codes(self):
        self.assertEqual(run_child(["axis_gate.py", "--case", VALID]).returncode, 0)
        self.assertEqual(run_child(["axis_gate.py", "--case", os.path.join(MISMATCH, "row_swap")]).returncode, 1)
        p = run_child(["axis_gate.py", "--case", os.path.join(BAD, "label_v3")])
        self.assertEqual((p.returncode, p.stdout), (2, ""))


class MutantRunner(unittest.TestCase):
    def test_timeout_is_not_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "x"), "TIMEOUT")
        self.assertFalse(mutants.is_killed(mutants.classify(None, "", True, "x")))

    def test_load_failure_is_crash(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "x"), "CRASH")

    def test_missing_marker_is_crash(self):
        self.assertEqual(mutants.classify(0, '{"failures": 3, "errors": 0}\n', False, "x"), "CRASH")

    def test_errors_only_is_crash(self):
        out = 'LOAD-MARKER x\n{"failures": 0, "errors": 2}\n'
        self.assertEqual(mutants.classify(1, out, False, "x"), "CRASH")

    def test_failure_after_marker_is_kill(self):
        out = 'LOAD-MARKER x\n{"failures": 1, "errors": 0}\n'
        self.assertEqual(mutants.classify(1, out, False, "x"), "KILLED-behaviour")

    def test_clean_run_survives(self):
        out = 'LOAD-MARKER x\n{"failures": 0, "errors": 0}\n'
        self.assertEqual(mutants.classify(0, out, False, "x"), "SURVIVED")

    def test_required_list(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(mutants.REQUIRED), 15)
        for r in mutants.REQUIRED:
            self.assertIn(r, names)
        self.assertEqual(len(set(names)), len(names))

    def test_tally(self):
        self.assertEqual(mutants.tally(["KILLED-behaviour", "CRASH", "TIMEOUT"]),
                         {"KILLED-behaviour": 1, "CRASH": 1, "TIMEOUT": 1, "SURVIVED": 0})


if __name__ == "__main__":
    unittest.main()
