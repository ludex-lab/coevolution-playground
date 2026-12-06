"""unittest suite for lineage.py (run: python3 -B test_lineage.py, or python3 -B -m unittest here)."""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import lineage  # noqa: E402
import mutants  # noqa: E402

FX = os.path.join(HERE, "fixtures")
REAL = os.path.join(FX, "real")
PLANTS = os.path.join(FX, "synthetic", "plants")
BASE = os.path.join(FX, "synthetic", "base")
W30 = "experiments/2026-11-21/w30-wave-chronicle/README.md"
W37 = "experiments/2026-11-28/w37-annal-heading-diff/README.md"
CCC = "experiments/2026-01-03/w90-ccc-three/README.md"


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = lineage.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def table_of(text):
    return text.split("## Table\n\n```\n", 1)[1].split("```", 1)[0].splitlines()


class Scratch(object):
    """A writable copy of a case directory."""

    def __init__(self, src):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "case")
        shutil.copytree(src, self.root)

    def path(self, rel):
        return os.path.join(self.root, *rel.split("/"))

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "wb") as fh:
            fh.write(text if isinstance(text, bytes) else text.encode("utf-8"))

    def read(self, rel):
        with open(self.path(rel), "rb") as fh:
            return fh.read()

    def repin(self, rel):
        lines = self.read("pins.txt").decode().splitlines()
        digest = hashlib.sha256(self.read(rel)).hexdigest()
        lines = ["%s  %s" % (digest, rel) if l.endswith("  " + rel) else l for l in lines]
        self.write("pins.txt", "\n".join(lines) + "\n")

    def close(self):
        self.tmp.cleanup()


class RealBytes(unittest.TestCase):
    def test_w30_readme_is_the_pinned_blob(self):
        with open(os.path.join(REAL, W30), "rb") as fh:
            data = fh.read()
        self.assertEqual(len(data), 7938)
        self.assertEqual(blob_id(data), "d2d605a037b27b52b1c8ed2cd71287e7f9efeab0")
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "29166e448deb5715255c116c5e8320baa558a994f27c123b505bd266847d3158")

    def test_w37_readme_is_the_pinned_blob(self):
        with open(os.path.join(REAL, W37), "rb") as fh:
            data = fh.read()
        self.assertEqual(len(data), 9166)
        self.assertEqual(blob_id(data), "388ed7208a1ab4688622e1cbdce7a2c0eba27340")

    def test_pins_file_matches(self):
        with open(os.path.join(REAL, "pins.txt"), encoding="utf-8") as fh:
            pins = dict(line.split("  ", 1)[::-1] for line in fh.read().splitlines())
        self.assertEqual(pins[W30], "29166e448deb5715255c116c5e8320baa558a994f27c123b505bd266847d3158")
        self.assertEqual(sorted(pins), [W30, W37])

    def test_real_case_exits_zero(self):
        code, out, err = run_cli(REAL)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Declared table: MATCH (6 rows)", out)

    def test_w30_edge_set_is_exactly_three(self):
        _, out, _ = run_cli(REAL)
        cited = sorted(l.split(" ")[2] for l in table_of(out) if l.startswith("w30-wave-chronicle "))
        self.assertEqual(cited, ["mb-evidence-binding", "w20-fidelity-audit", "w25-daily-issue-index"])
        for line in table_of(out):
            self.assertEqual(line.split(" ")[1], "ok")

    def test_path_slug_on_line_54(self):
        _, out, _ = run_cli(REAL)
        self.assertIn("| w30-wave-chronicle | mb-evidence-binding | L54 path |", out)

    def test_plain_text_names_on_line_11(self):
        _, out, _ = run_cli(REAL)
        self.assertIn("| w30-wave-chronicle | w20-fidelity-audit | L11 plain |", out)
        self.assertIn("| w30-wave-chronicle | w25-daily-issue-index | L11 plain |", out)

    def test_w37_names_w30_and_bare_number_is_not_extra(self):
        _, out, _ = run_cli(REAL)
        cited = sorted(l.split(" ")[2] for l in table_of(out) if l.startswith("w37-annal-heading-diff "))
        self.assertEqual(cited, ["mb-forecast-or-already-known", "w25-daily-issue-index", "w30-wave-chronicle"])
        self.assertIn("- w30-wave-chronicle: w37-annal-heading-diff", out)

    def test_build_number_in_w30_is_not_an_edge(self):
        with open(os.path.join(REAL, W30), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("build #1", text)
        self.assertEqual([m for m in lineage.mentions(text, {})
                          if m[1] == "pr"], [])

    def test_real_landed_entries(self):
        with open(os.path.join(REAL, "landed.json"), encoding="utf-8") as fh:
            entries = {e["slug"]: (e["date"], e["pr"]) for e in json.load(fh)["experiments"]}
        self.assertEqual(entries, {
            "w20-fidelity-audit": ("2026-11-11", 116),
            "w25-daily-issue-index": ("2026-11-16", 140),
            "mb-evidence-binding": ("2026-11-21", 153),
            "w30-wave-chronicle": ("2026-11-21", 154),
            "mb-forecast-or-already-known": ("2026-11-28", 168),
            "w37-annal-heading-diff": ("2026-11-28", 169)})


class Plants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code, cls.out, cls.err = run_cli(PLANTS)
        cls.table = table_of(cls.out)

    def test_matches_declared(self):
        self.assertEqual((self.code, self.err), (0, ""))
        self.assertIn("Declared table: MATCH (15 rows)", self.out)

    def test_plain_text_mention_counts(self):
        self.assertIn("w90-beta-mid ok w90-alpha-base", self.table)

    def test_backtick_mention_counts(self):
        self.assertIn("w90-beta-mid ok mb-foo-bar", self.table)

    def test_path_slug_counts(self):
        self.assertIn("w90-gamma-late ok w90-alpha-base", self.table)
        self.assertIn("| w90-gamma-late | w90-alpha-base | L4 path |", self.out)

    def test_later_citation_is_flagged_not_counted(self):
        self.assertIn("w90-alpha-base cites_later w90-beta-mid", self.table)
        self.assertNotIn("- w90-beta-mid: w90-alpha-base", self.out)
        self.assertIn("- cites_later: w90-alpha-base -> w90-beta-mid", self.out)

    def test_unresolved_name_is_flagged(self):
        self.assertIn("w90-beta-mid unresolved w90-ghost-name", self.table)

    def test_unmapped_prefix_is_flagged(self):
        self.assertIn("w90-pr-target unmapped w91-unmapped-thing", self.table)
        self.assertIn("w90-pr-target unmapped 01-old-style-thing", self.table)

    def test_whole_token_only(self):
        self.assertIn("w90-gamma-late unresolved mb-foo-bar-baz", self.table)
        self.assertNotIn("w90-gamma-late ok mb-foo-bar", self.table)

    def test_self_name_and_self_pr_ignored(self):
        self.assertFalse([l for l in self.table if l.startswith("w90-alpha-base ok")])
        self.assertNotIn("w90-alpha-base ok w90-alpha-base", self.table)

    def test_same_day_order_by_pr(self):
        self.assertIn("w90-delta-same ok w90-gamma-late", self.table)
        self.assertIn("w90-gamma-late cites_later w90-delta-same", self.table)

    def test_same_day_same_pr_is_hold(self):
        self.assertIn("w90-twin-one order_unknown w90-twin-two", self.table)
        self.assertIn("- HOLD order_unknown: w90-twin-one -> w90-twin-two", self.out)
        self.assertNotIn("w90-twin-two", self.out.split("## Built on by")[1].split("## Flags")[0])

    def test_pr_number_resolves_only_through_landed(self):
        self.assertIn("w90-pr-target ok w90-beta-mid", self.table)
        self.assertIn("w90-pr-target ok w90-alpha-base", self.table)
        self.assertIn("w90-pr-target unresolved PR#4242", self.table)
        self.assertIn("w90-pr-target unresolved PR#9005", self.table)
        self.assertNotIn("w90-pr-target order_unknown w90-twin-one", self.table)

    def test_bare_number_and_build_number_are_not_edges(self):
        self.assertNotIn("w90-pr-target cites_later w90-gamma-late", self.table)
        self.assertNotIn("w90-pr-target ok w90-build-one", self.table)
        self.assertEqual([l for l in self.table if "w90-gamma-late" in l and l.startswith("w90-pr-target")], [])

    def test_quiet_readmes_listed(self):
        quiet = self.out.split("## READMEs naming no earlier experiment\n\n")[1].split("\n", 1)[0]
        self.assertEqual(quiet, "mb-foo-bar, w90-alpha-base, w90-twin-one")

    def test_flags_never_in_edges_section(self):
        edges = self.out.split("## Edges")[1].split("## Built on by")[0]
        for word in ("cites_later", "unresolved", "unmapped", "order_unknown"):
            self.assertNotIn(word, edges)

    def test_table_is_sorted(self):
        keys = [(l.split(" ")[0], l.split(" ")[2], l.split(" ")[1]) for l in self.table]
        self.assertEqual(keys, sorted(keys))


class Mentions(unittest.TestCase):
    def kinds(self, text):
        return [(m[1], m[2]) for m in lineage.mentions(text, {})]

    def test_kinds(self):
        self.assertEqual(self.kinds("see w30-aa-bb here"), [("plain", ("name", "w30-aa-bb"))])
        self.assertEqual(self.kinds("see `w30-aa-bb` here"), [("backtick", ("name", "w30-aa-bb"))])
        self.assertEqual(self.kinds("see `x/w30-aa-bb/y`"), [("path", ("name", "w30-aa-bb"))])
        self.assertEqual(self.kinds("see w30-aa-bb/README.md"), [("path", ("name", "w30-aa-bb"))])

    def test_whole_token(self):
        self.assertEqual(self.kinds("mb-aa-bb-cc"), [("plain", ("name", "mb-aa-bb-cc"))])
        self.assertEqual(self.kinds("xmb-aa-bb"), [])
        self.assertEqual(self.kinds("mb-aa-bb_x"), [])

    def test_dates_and_stars_are_not_names(self):
        self.assertEqual(self.kinds("2026-11-21 and 11-15..11-21 and mb-* and w*"), [])

    def test_pr_forms(self):
        self.assertEqual(self.kinds("PR #12"), [("pr", ("pr", 12))])
        self.assertEqual(self.kinds("x/pull/345 y"), [("pr", ("pr", 345))])
        self.assertEqual(self.kinds("build #1, (#154), #7"), [])
        self.assertEqual(self.kinds("PR #0 PR #012 pr #5 PR# 5"), [])
        self.assertEqual(self.kinds("PR #1234567"), [])

    def test_line_numbers(self):
        self.assertEqual([m[0] for m in lineage.mentions("a\nb\nPR #4\n", {})], [3])

    def test_order_class(self):
        landed = {"a-b": {"date": "2026-01-01", "pr": 5}, "c-d": {"date": "2026-01-02", "pr": 1},
                  "e-f": {"date": "2026-01-02", "pr": 1}, "g-h": {"date": "2026-01-02", "pr": 2}}
        self.assertEqual(lineage.order_class("a-b", "c-d", landed), "ok")
        self.assertEqual(lineage.order_class("c-d", "a-b", landed), "cites_later")
        self.assertEqual(lineage.order_class("c-d", "e-f", landed), "order_unknown")
        self.assertEqual(lineage.order_class("c-d", "g-h", landed), "ok")
        self.assertEqual(lineage.order_class("g-h", "c-d", landed), "cites_later")


class Determinism(unittest.TestCase):
    def test_two_runs_identical(self):
        for case in (REAL, PLANTS, os.path.join(FX, "mismatch", "row_order_swap")):
            self.assertEqual(run_cli(case), run_cli(case))

    def test_output_has_no_time_or_path(self):
        _, out, _ = run_cli(REAL)
        self.assertNotIn(HERE, out)
        self.assertIsNone(re.search(r"\b20[0-9]{2}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:", out))


LANDED_TEXT = ('{"experiments": [{"slug": "w90-aaa-one", "date": "2026-01-01", "pr": 9001}, '
               '{"slug": "w90-bbb-two", "date": "2026-01-02", "pr": 9002}, '
               '{"slug": "w90-ccc-three", "date": "2026-01-03", "pr": 9003}]}')


class Deny(unittest.TestCase):
    CODES = ("missing_input", "bad_json", "unknown_key", "pin_mismatch", "unpinned_input", "timeout")

    def check_deny(self, argv, code):
        rc, out, err = run_cli(*argv)
        self.assertEqual(rc, 2, err)
        self.assertEqual(out, "")
        self.assertRegex(err, r"\ADENY %s: [^\n]+\n\Z" % code)
        self.assertEqual(err.count("\n"), 1)

    def test_landed_text_control_is_valid(self):
        s = Scratch(BASE)
        try:
            s.write("landed.json", LANDED_TEXT)
            self.assertEqual(run_cli(s.root)[0], 0)
        finally:
            s.close()

    def test_codes_listed(self):
        self.assertEqual(lineage.DENY_CODES, self.CODES)

    def test_one_fixture_per_code(self):
        with open(os.path.join(FX, "deny", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        self.assertEqual(sorted(expected.values()), sorted(self.CODES))
        for name, code in sorted(expected.items()):
            case = os.path.join(FX, "deny", name)
            args = []
            if os.path.exists(os.path.join(case, "args")):
                with open(os.path.join(case, "args"), encoding="utf-8") as fh:
                    args = fh.read().split()
            self.check_deny([case] + args, code)

    def test_cli_deny_via_subprocess(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "lineage.py"),
                               os.path.join(FX, "deny", "pin_mismatch")], capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertRegex(proc.stderr, r"\ADENY pin_mismatch: ")

    def test_timeout_is_deny_with_expiry_deny(self):
        self.assertEqual(lineage.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})
        self.check_deny([REAL, "--timeout", "0"], "timeout")
        with self.assertRaises(lineage.Deny):
            lineage.Clock(0).check()
        lineage.Clock(300).check()

    def test_missing_each_input(self):
        for name in ("landed.json", "prefixes.json", "pins.txt", "declared.txt"):
            s = Scratch(BASE)
            try:
                os.remove(s.path(name))
                self.check_deny([s.root], "missing_input")
            finally:
                s.close()

    def test_missing_case_and_args(self):
        self.check_deny([os.path.join(FX, "no_such_case")], "missing_input")
        self.check_deny([], "missing_input")

    def test_pinned_readme_missing(self):
        s = Scratch(BASE)
        try:
            os.remove(s.path(CCC))
            self.check_deny([s.root], "missing_input")
        finally:
            s.close()

    def test_bad_arguments(self):
        self.check_deny([REAL, "--bogus"], "unknown_key")
        self.check_deny([REAL, REAL], "unknown_key")
        self.check_deny([REAL, "--timeout", "abc"], "bad_json")
        self.check_deny([REAL, "--timeout"], "bad_json")
        self.check_deny([REAL, "--timeout", "-1"], "bad_json")

    def mutate_landed(self, fn, code):
        s = Scratch(BASE)
        try:
            doc = json.loads(s.read("landed.json"))
            fn(doc)
            s.write("landed.json", json.dumps(doc))
            self.check_deny([s.root], code)
        finally:
            s.close()

    def test_landed_variants(self):
        def top_extra(d): d["extra"] = 1
        def top_missing(d): del d["experiments"]
        def not_list(d): d["experiments"] = {}
        def empty(d): d["experiments"] = []
        def entry_extra(d): d["experiments"][0]["note"] = "x"
        def entry_missing(d): del d["experiments"][0]["pr"]
        def entry_not_obj(d): d["experiments"][0] = "w90-aaa-one"
        def pr_float(d): d["experiments"][0]["pr"] = 1.5
        def pr_bool(d): d["experiments"][0]["pr"] = True
        def pr_zero(d): d["experiments"][0]["pr"] = 0
        def pr_huge(d): d["experiments"][0]["pr"] = 10 ** 9
        def pr_str(d): d["experiments"][0]["pr"] = "9001"
        def date_bad(d): d["experiments"][0]["date"] = "2026-02-30"
        def date_short(d): d["experiments"][0]["date"] = "2026-1-1"
        def date_int(d): d["experiments"][0]["date"] = 20260101
        def slug_upper(d): d["experiments"][0]["slug"] = "W90-Aaa-One"
        def slug_nohyphen(d): d["experiments"][0]["slug"] = "w90"
        def slug_int(d): d["experiments"][0]["slug"] = 5
        def slug_dup(d): d["experiments"][1]["slug"] = d["experiments"][0]["slug"]
        cases = [(top_extra, "unknown_key"), (entry_extra, "unknown_key"), (top_missing, "bad_json"),
                 (not_list, "bad_json"), (empty, "bad_json"), (entry_missing, "bad_json"),
                 (entry_not_obj, "bad_json"), (pr_float, "bad_json"), (pr_bool, "bad_json"),
                 (pr_zero, "bad_json"), (pr_huge, "bad_json"), (pr_str, "bad_json"), (date_bad, "bad_json"),
                 (date_short, "bad_json"), (date_int, "bad_json"), (slug_upper, "bad_json"),
                 (slug_nohyphen, "bad_json"), (slug_int, "bad_json"), (slug_dup, "bad_json")]
        for fn, code in cases:
            with self.subTest(fn.__name__):
                self.mutate_landed(fn, code)

    def test_json_text_variants(self):
        texts = {
            "duplicate_key": LANDED_TEXT.replace('{"experiments"', '{"experiments": [], "experiments"'),
            "duplicate_key_in_entry": LANDED_TEXT.replace('"slug": "w90-aaa-one"', '"slug": "w90-aaa-one", "slug": "w90-aaa-one"'),
            "nan": '{"experiments": [{"slug": "w90-aaa-one", "date": "2026-01-01", "pr": NaN}]}',
            "infinity": '{"experiments": [{"slug": "w90-aaa-one", "date": "2026-01-01", "pr": Infinity}]}',
            "empty_file": "",
            "array": "[]",
            "deep": '{"experiments": [[[[[[[[[1]]]]]]]]]}',
            "bom": "\ufeff" + '{"experiments": []}',
            "cr": '{"experiments": [\r\n]}',
            "trailing_garbage": '{"experiments": []} x',
        }
        for name, text in texts.items():
            with self.subTest(name):
                s = Scratch(BASE)
                try:
                    s.write("landed.json", text)
                    self.check_deny([s.root], "bad_json")
                finally:
                    s.close()

    def test_non_utf8_and_oversize_json(self):
        for name, data in (("latin1", b'{"experiments": "\xe9"}'), ("big", b" " * 70000)):
            with self.subTest(name):
                s = Scratch(BASE)
                try:
                    s.write("landed.json", data)
                    self.check_deny([s.root], "bad_json")
                finally:
                    s.close()

    def test_prefix_variants(self):
        bodies = {"extra": ('{"slug_prefixes": [], "x": 1}', "unknown_key"),
                  "missing": ("{}", "bad_json"), "not_list": ('{"slug_prefixes": "w90"}', "bad_json"),
                  "int": ('{"slug_prefixes": [90]}', "bad_json"),
                  "upper": ('{"slug_prefixes": ["W90"]}', "bad_json"),
                  "dup": ('{"slug_prefixes": ["w90", "w90"]}', "bad_json"),
                  "hyphen": ('{"slug_prefixes": ["w-90"]}', "bad_json")}
        for name, (text, code) in bodies.items():
            with self.subTest(name):
                s = Scratch(BASE)
                try:
                    s.write("prefixes.json", text)
                    self.check_deny([s.root], code)
                finally:
                    s.close()

    def test_pins_variants(self):
        with open(os.path.join(BASE, CCC), "rb") as fh:
            good = "%s  %s\n" % (hashlib.sha256(fh.read()).hexdigest(), CCC)
        h = good.split("  ")[0]
        bodies = {"empty": "", "no_final_newline": good[:-1], "blank_line": good + "\n",
                  "one_space": "%s %s\n" % (h, CCC), "upper_hash": "%s  %s\n" % (h.upper(), CCC),
                  "short_hash": "%s  %s\n" % (h[:63], CCC), "bad_path": "%s  notes/README.md\n" % h,
                  "dup": good + good, "cr": good.replace("\n", "\r\n"),
                  "not_landed": "%s  experiments/2026-01-03/w90-nope-none/README.md\n" % h,
                  "wrong_date": "%s  experiments/2026-01-04/w90-ccc-three/README.md\n" % h}
        for name, text in bodies.items():
            with self.subTest(name):
                s = Scratch(BASE)
                try:
                    s.write("pins.txt", text)
                    rc, out, err = run_cli(s.root)
                    self.assertEqual((rc, out), (2, ""))
                    self.assertRegex(err, r"\ADENY (bad_json|unpinned_input|missing_input): ")
                finally:
                    s.close()

    def test_pinned_readme_must_be_a_landed_experiment_of_that_date(self):
        for rel in ("experiments/2026-01-03/w90-nope-none/README.md",
                    "experiments/2026-01-04/w90-ccc-three/README.md"):
            with self.subTest(rel):
                s = Scratch(BASE)
                try:
                    os.remove(s.path(CCC))
                    s.write(rel, "Names w90-aaa-one\n")
                    s.write("pins.txt", "%s  %s\n" % (hashlib.sha256(s.read(rel)).hexdigest(), rel))
                    self.check_deny([s.root], "bad_json")
                finally:
                    s.close()

    def test_flipped_byte_in_real_readme_is_pin_mismatch(self):
        s = Scratch(REAL)
        try:
            data = bytearray(s.read(W30))
            data[100] ^= 1
            s.write(W30, bytes(data))
            self.check_deny([s.root], "pin_mismatch")
        finally:
            s.close()

    def test_unpinned_files(self):
        for rel in ("experiments/2026-01-02/w90-bbb-two/README.md", "experiments/notes.txt",
                    "experiments/2026-01-03/w90-ccc-three/demo.py"):
            with self.subTest(rel):
                s = Scratch(BASE)
                try:
                    s.write(rel, "x\n")
                    self.check_deny([s.root], "unpinned_input")
                finally:
                    s.close()

    def test_pinned_readme_not_utf8(self):
        s = Scratch(BASE)
        try:
            s.write(CCC, b"Names w90-aaa-one \xff\xfe\n")
            s.repin(CCC)
            self.check_deny([s.root], "bad_json")
        finally:
            s.close()

    def test_pinned_symlink_is_denied(self):
        s = Scratch(BASE)
        try:
            target = s.path("elsewhere.md")
            shutil.copyfile(s.path(CCC), target)
            os.remove(s.path(CCC))
            os.symlink(target, s.path(CCC))
            self.check_deny([s.root], "bad_json")
        finally:
            s.close()

    def test_declared_variants(self):
        bodies = {"cr": "w90-ccc-three ok w90-aaa-one\r\n", "no_final_newline": "w90-ccc-three ok w90-aaa-one",
                  "blank_line": "\n\n", "bad_class": "w90-ccc-three fine w90-aaa-one\n",
                  "two_fields": "w90-ccc-three ok\n", "upper": "W90-ccc-three ok w90-aaa-one\n"}
        for name, text in bodies.items():
            with self.subTest(name):
                s = Scratch(BASE)
                try:
                    s.write("declared.txt", text)
                    self.check_deny([s.root], "bad_json")
                finally:
                    s.close()

    def test_failure_leaves_stdout_empty_even_after_partial_work(self):
        s = Scratch(REAL)
        try:
            data = bytearray(s.read(W37))
            data[50] ^= 1
            s.write(W37, bytes(data))
            self.check_deny([s.root], "pin_mismatch")
        finally:
            s.close()


class Mismatch(unittest.TestCase):
    NAMES = ("wrong_class", "missing_row", "extra_row", "row_order_swap", "flag_not_declared")

    def test_each_fixture_exits_one(self):
        for name in self.NAMES:
            with self.subTest(name):
                code, out, err = run_cli(os.path.join(FX, "mismatch", name))
                self.assertEqual((code, err), (1, ""))
                self.assertIn("Declared table: MISMATCH", out)

    def test_every_fixture_dir_is_listed(self):
        self.assertEqual(sorted(os.listdir(os.path.join(FX, "mismatch"))), sorted(self.NAMES))

    def test_order_swap_with_equal_rows_still_fails(self):
        code, out, _ = run_cli(os.path.join(FX, "mismatch", "row_order_swap"))
        self.assertEqual(code, 1)
        self.assertIn("- same rows, different order", out)

    def test_undeclared_flag_is_a_mismatch(self):
        _, out, _ = run_cli(os.path.join(FX, "mismatch", "flag_not_declared"))
        self.assertIn("- observed only: w90-ccc-three unresolved w90-zzz-ghost", out)

    def test_wrong_class_reports_both_sides(self):
        _, out, _ = run_cli(os.path.join(FX, "mismatch", "wrong_class"))
        self.assertIn("- observed only: w90-ccc-three ok w90-bbb-two", out)
        self.assertIn("- declared only: w90-ccc-three cites_later w90-bbb-two", out)

    def test_cli_exit_one_via_subprocess(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "lineage.py"),
                               os.path.join(FX, "mismatch", "wrong_class")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stderr, "")

    def test_cli_exit_zero_via_subprocess(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "lineage.py"), REAL],
                              capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))


class Demo(unittest.TestCase):
    def test_demo_equals_transcript(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")],
                              capture_output=True, text=True, cwd=HERE)
        with open(os.path.join(HERE, "transcript.md"), encoding="utf-8") as fh:
            self.assertEqual(proc.stdout, fh.read())
        self.assertEqual(proc.returncode, 0)


class Runner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))

    def test_crash_is_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_probe_required(self):
        self.assertEqual(mutants.classify(0, '{"failures": 3, "errors": 0}', False, "m"), "CRASH")

    def test_errors_only_is_a_crash(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}', False, "m"), "CRASH")

    def test_failures_kill_and_clean_survives(self):
        self.assertEqual(mutants.classify(1, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}', False, "m"),
                         "KILLED-behaviour")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}', False, "m"),
                         "SURVIVED")
        self.assertTrue(mutants.is_killed("KILLED-behaviour"))
        self.assertFalse(mutants.is_killed("SURVIVED"))

    def test_timeout_setting(self):
        self.assertEqual(mutants.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})

    def test_required_mutants_present_and_unique(self):
        names = [m[0] for m in mutants.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        for need in mutants.REQUIRED:
            self.assertIn(need, names)


if __name__ == "__main__":
    unittest.main()
