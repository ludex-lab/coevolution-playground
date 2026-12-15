"""Logic tests: hand-written fixture table, golden output, algebra and the status x tier x kinds grid."""

import itertools
import unittest

import fixtures as F
import licensor as L
import oracle as O

# Second, independent hand-written table: exact stdout for chosen fixtures.
GOLDEN = {
    "healthy_monitor_use": (0, [
        'HEALTHY scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=licensed declared=licensed links=[artifact->monitor@e1=supported]",
    ]),
    "leap_visibility_to_faithfulness": (1, [
        'ESCALATE scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=not_licensed declared=licensed links=[disclosure@e0=supported; model->trace@-=not shown]",
        "ESCALATE missing_required_link c1:model->trace",
        "ESCALATE overclaim c1",
    ]),
    "sort_order_mix": (1, [
        'ESCALATE scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=conditionally_licensed declared=licensed links=[trace->output@e1=assumed]",
        "ESCALATE overclaim c1",
        "HOLD assumed_without_test_plan e1",
    ]),
    "mixed_honest": (1, [
        'HOLD scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=not_licensed declared=not_licensed links=[disclosure@e0=supported; model->trace@e1=not shown]",
        "c2 computed=conditionally_licensed declared=conditionally_licensed links=[trace->output@e2=assumed]",
        "c3 computed=licensed declared=licensed links=[disclosure@e0=supported]",
        "HOLD not_fully_licensed c1",
        "HOLD not_fully_licensed c2",
    ]),
    "safety_property_overclaim": (1, [
        'ESCALATE scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=not_licensed declared=licensed links=[disclosure@e1=supported]",
        "ESCALATE overclaim c1",
        "HOLD unmapped_property c1:safety",
    ]),
    "monitor_tier_iii_under_tier_ii": (1, [
        'ESCALATE scope="toy fixture" checks=declared-consistency-not-truth',
        "c1 computed=not_licensed declared=licensed links=[artifact->monitor@e1=not shown]",
        "ESCALATE overclaim c1",
        "ESCALATE tier_mismatch c1:e1",
    ]),
    "scope_line_breakers": (0, [
        'HEALTHY scope="a\\u2028b\\u2029c\\x0ad\\x0de\\x1bf\\ud800g\\\\h" checks=declared-consistency-not-truth',
        "c1 computed=licensed declared=licensed links=[artifact->monitor@e1=supported]",
    ]),
}


def by_name(name):
    for row in F.LOGIC:
        if row[0] == name:
            return row
    raise KeyError(name)


class FixtureTable(unittest.TestCase):
    def test_every_logic_fixture_matches_hand_table(self):
        for name, doc, verdict, labels, finds in F.LOGIC:
            with self.subTest(name=name):
                code, out, err = L.check_bytes(F.to_bytes(doc))
                self.assertEqual(err, "")
                self.assertEqual(code, 0 if verdict == "HEALTHY" else 1)
                lines = out.splitlines()
                self.assertEqual(lines[0].split(" ")[0], verdict)
                got_labels = dict((ln.split(" ")[0], ln.split(" ")[1].split("=")[1])
                                  for ln in lines[1:1 + len(labels)])
                self.assertEqual(got_labels, labels)
                self.assertEqual([tuple(ln.split(" ")) for ln in lines[1 + len(labels):]], finds)

    def test_oracle_matches_hand_table(self):
        for name, doc, verdict, labels, finds in F.LOGIC:
            with self.subTest(name=name):
                o = O.judge(doc)
                self.assertEqual(o["verdict"], verdict)
                self.assertEqual(o["labels"], labels)
                self.assertEqual(o["findings"], set((c, s) for _, c, s in finds))

    def test_golden_stdout(self):
        for name, (code, lines) in sorted(GOLDEN.items()):
            with self.subTest(name=name):
                got = L.check_bytes(F.to_bytes(by_name(name)[1]))
                self.assertEqual(got, (code, "\n".join(lines) + "\n", ""))

    def test_fixture_count(self):
        self.assertGreaterEqual(len(F.LOGIC), 30)

    def test_every_finding_code_has_a_fixture(self):
        seen = set(c for row in F.LOGIC for _, c, _ in row[4])
        self.assertEqual(seen, set(L.FINDING_CODES))

    def test_known_limit_masquerade_is_healthy(self):
        name, doc, verdict, _, _ = by_name("mislabel_workaround_known_limit")
        self.assertEqual(L.check_bytes(F.to_bytes(doc))[0], 0)
        self.assertIn("KNOWN LIMIT", doc["conclusions"][0]["use"])

    def test_use_kind_closes_the_honest_label_gap(self):
        self.assertEqual(L.check_bytes(F.to_bytes(by_name("use_kind_leap")[1]))[0], 1)


class Wording(unittest.TestCase):
    def test_unsupported_prints_not_shown_only(self):
        for name, doc, _, _, _ in F.LOGIC:
            out = L.check_bytes(F.to_bytes(doc))[1].lower()
            with self.subTest(name=name):
                self.assertNotIn("absent", out)
                self.assertNotIn("false", out)

    def test_not_shown_appears_for_unsupported(self):
        out = L.check_bytes(F.to_bytes(by_name("unsupported_beats_assumed")[1]))[1]
        self.assertIn("disclosure@e1=not shown", out)

    def test_every_hold_has_a_reason_line(self):
        for name, doc, verdict, labels, finds in F.LOGIC:
            if verdict == "HOLD":
                with self.subTest(name=name):
                    self.assertTrue(any(sev == "HOLD" for sev, _, _ in finds))

    def test_determinism_two_runs(self):
        for name, doc, _, _, _ in F.LOGIC:
            self.assertEqual(L.check_bytes(F.to_bytes(doc)), L.check_bytes(F.to_bytes(doc)))


class Algebra(unittest.TestCase):
    def test_363_status_tuples_equal_order_minimum(self):
        count = 0
        for k in range(1, 6):
            for combo in itertools.product(L.STATUSES, repeat=k):
                self.assertEqual(L.license_label(list(combo)), O.label_min(list(combo)))
                count += 1
        self.assertEqual(count, 363)

    def test_unsupported_dominates_assumed(self):
        self.assertEqual(L.license_label(["assumed"] * 4 + ["unsupported"]), "not_licensed")

    def test_order_independence(self):
        for combo in itertools.product(L.STATUSES, repeat=3):
            labels = set(L.license_label(list(p)) for p in itertools.permutations(combo))
            self.assertEqual(len(labels), 1)


def grid_cases(conclusion_tiers=("I", "II", "III", "IV")):
    subsets = [list(c) for r in range(7) for c in itertools.combinations(L.KINDS, r)]
    prop_of = dict((v, k) for k, v in L.PROPERTY_ITEM.items())
    use_of = dict((v[0], k) for k, v in L.USE_KINDS.items() if len(v) == 1)
    for item in L.ITEMS:
        for status in L.STATUSES:
            for tier in L.TIERS:
                for kinds in subsets:
                    for ctier in conclusion_tiers:
                        extra = {"how_to_test": "rerun"}
                        if item == "artifact->monitor":
                            extra["monitor"] = F.mon()
                        prop = prop_of[item]
                        use = use_of.get(prop, "explain_decision")
                        props = [prop] if prop != "mechanistic_faithfulness" else ["mechanistic_faithfulness"]
                        doc = F.statement([F.ev("e1", item, status, tier, kinds, **extra)],
                                          [F.con("c1", use, ctier, props, ["e1"], "licensed")])
                        yield item, status, tier, kinds, ctier, doc


def closed_form(item, status, tier, kinds, ctier):
    if status != "supported":
        return {"assumed": "conditionally_licensed", "unsupported": "not_licensed"}[status]
    need = {"disclosure": {"availability"}, "model->trace": {"representation", "causal"},
            "trace->output": {"trace_edit"}, "artifact->monitor": {"monitor_accuracy"},
            "localization": {"intervention"}}[item]
    if not need <= set(kinds):
        return "not_licensed"
    if item in ("model->trace", "localization") and tier != "I":
        return "not_licensed"
    if item in ("disclosure", "artifact->monitor") and (tier == "I" or tier != ctier):
        return "not_licensed"
    return "licensed"


class Grid(unittest.TestCase):
    def test_status_tier_kinds_grid_three_ways(self):
        n = 0
        for item, status, tier, kinds, ctier, doc in grid_cases():
            res = L.evaluate(L.validate(doc))
            want = closed_form(item, status, tier, kinds, ctier)
            self.assertEqual(res["rows"][0][1], want, (item, status, tier, kinds, ctier))
            o = O.judge(doc)
            self.assertEqual(o["labels"]["c1"], want)
            self.assertEqual(o["findings"], set(res["findings"]))
            self.assertEqual(o["verdict"], res["verdict"])
            n += 1
        self.assertEqual(n, 5 * 3 * 4 * 64 * 4)


if __name__ == "__main__":
    unittest.main()
