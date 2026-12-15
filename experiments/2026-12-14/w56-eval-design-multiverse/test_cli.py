"""CLI contract: pinned scenarios, fixtures, fixed DENY template, precedence, caps, bit budget."""
import io, json, os, re, sys, unittest
from fractions import Fraction
from w56_common import HERE, FX, QUICK, cli, cases
import proto
import oracle


def fx(name):
    return os.path.join(FX, name)


def run_doc(doc):
    return proto.report(proto.validate(proto.parse_text(json.dumps(doc))))[1]


def load_fx(name):
    with open(fx(name)) as fh:
        return json.load(fh)


PINNED = {
    "a_robust": ("HEALTHY robust", "reversals=0/95", "interaction=false", "most_fragile_ties=none"),
    "b_fragile_one_dim": ("ESCALATE fragile", "reversals=10/95", "interaction=false", "most_fragile_ties=format"),
    "c_interaction_only": ("ESCALATE interaction_only", "reversals=0/95", "interaction=true", "most_fragile_ties=format,rule"),
    "d_unmeasured": ("HOLD baseline_unmeasured", "reversals=n/a", "interaction=n/a", "most_fragile_ties=none"),
    "e_between_bands": ("HOLD between_bands", "reversals=0/95", "interaction=false", "most_fragile_ties=rule"),
}
LINE_KEYS = ["", "baseline=", "grid_flips=", "reversals=", "sweep_flips=", "interaction=", "most_fragile=", "most_fragile_ties=",
             "dim format ", "dim scale ", "dim threshold ", "dim order ", "dim sample_n ", "dim rule "]


class TestPinned(unittest.TestCase):
    def test_pinned_scenarios(self):
        for name, (head, rev, inter, ties) in PINNED.items():
            rc, so, se = cli(fx("scen_%s.json" % name))
            lines = so.decode().splitlines()
            self.assertEqual(se, b"")
            self.assertEqual(rc, 0 if head.startswith("HEALTHY") else 1)
            self.assertEqual(len(lines), 14)
            for i, k in enumerate(LINE_KEYS[1:], 1):
                self.assertTrue(lines[i].startswith(k), (name, i))
            self.assertEqual((lines[0], lines[3], lines[5], lines[7]), (head, rev, inter, ties))

    def test_scenario_flip_counts(self):
        self.assertEqual(run_doc(load_fx("scen_c_interaction_only.json"))[2], "grid_flips=16/95 flip_rate=16/95")
        self.assertEqual(run_doc(load_fx("scen_e_between_bands.json"))[2], "grid_flips=28/95 flip_rate=28/95")
        self.assertEqual(run_doc(load_fx("scen_b_fragile_one_dim.json"))[2], "grid_flips=42/95 flip_rate=42/95")

    def test_scenario_d_pair_rate_na(self):
        out = run_doc(load_fx("scen_d_unmeasured.json"))
        self.assertEqual(out[13], "dim rule sweep=n/a pairs=0/0 skipped=48 pair_rate=n/a")
        self.assertEqual(out[8], "dim format sweep=n/a pairs=0/24 skipped=24 pair_rate=0")

    def test_single_level_dim_na_next_to_measured(self):
        out = run_doc(load_fx("beh_single_level_dim.json"))
        self.assertEqual(out[13], "dim rule sweep=0/0 pairs=0/0 skipped=0 pair_rate=n/a")
        self.assertEqual(out[6], "most_fragile=format")
        self.assertEqual(out[7], "most_fragile_ties=format")

    def test_all_fixture_outputs(self):
        for name, e in sorted(cases().items()):
            if "exit" not in e or "budget" in e or (QUICK and name.startswith("grid_4050")):
                continue
            rc, so, se = cli(fx(name), timeout=180)
            self.assertEqual(rc, e["exit"], name)
            if e["exit"] == 2:
                self.assertEqual(so, b"", name)
                self.assertEqual(se, ("DENY %s: %s\n" % (e["code"], proto.DETAIL[e["code"]])).encode(), name)
            else:
                self.assertEqual(se, b"", name)
                self.assertEqual(so.decode().splitlines(), e["stdout"], name)


class TestGateLines(unittest.TestCase):
    def test_escalate_boundaries_hold_interaction_label(self):
        for name in ("bnd_escalate_eq_c_1_6.json", "bnd_escalate_eq_c_16_95.json"):
            out = run_doc(load_fx(name))
            self.assertEqual((out[0], out[4], out[5]), ("ESCALATE fragile", "sweep_flips=0/7", "interaction=true"))

    def test_healthy_boundary_and_d10(self):
        self.assertEqual(run_doc(load_fx("bnd_healthy_eq_c_16_95.json"))[0], "HEALTHY robust")
        out = run_doc(load_fx("d10_healthy_with_sweep_flip.json"))
        self.assertEqual(out[0], "HEALTHY robust")
        self.assertEqual(out[4], "sweep_flips=1/7")

    def test_ratio_equal_floor_is_tie(self):
        out = run_doc(load_fx("bnd_ratio_eq_floor.json"))
        self.assertTrue(out[1].startswith("baseline=TIE "))

    def test_mut_boundary(self):
        out = run_doc(load_fx("mut_boundary.json"))
        self.assertEqual(out[:3], ["ESCALATE fragile", "baseline=TIE cells=2 measured=1 unmeasured=0", "grid_flips=1/1 flip_rate=1"])

    def test_reversal_only_gate_sensitivity(self):
        # documented sensitivity only: the real gate still reads flip_rate
        def rev_gate(name):
            doc = load_fx(name)
            m = proto.validate(proto.parse_text(json.dumps(doc)))
            res = proto.analyse(m)
            rate = Fraction(res["revs"], res["measured"])
            swf = sum(1 for d in proto.DIMS for _ in [0] if False)
            lv = [m["dims"][d][0] for d in proto.DIMS]
            bi = tuple(lv[i].index(m["dims"][d][1]) for i, d in enumerate(proto.DIMS))
            cells = {}
            import itertools
            for ix in itertools.product(*[range(len(x)) for x in lv]):
                cells[ix] = proto.conclude(m, tuple(lv[i][ix[i]] for i in range(6)))
            for i in range(6):
                for j in range(len(lv[i])):
                    if j != bi[i]:
                        swf += proto.reverses(cells[bi[:i] + (j,) + bi[i + 1:]], res["base"])
            if rate >= m["emin"]:
                return "ESCALATE fragile", rate
            if swf == 0 and rate > m["hmax"]:
                return "ESCALATE interaction_only", rate
            if rate <= m["hmax"]:
                return "HEALTHY robust", rate
            return "HOLD between_bands", rate
        self.assertEqual(rev_gate("scen_c_interaction_only.json")[0], "HEALTHY robust")
        self.assertEqual(rev_gate("scen_e_between_bands.json")[0], "HEALTHY robust")
        self.assertEqual(rev_gate("scen_b_fragile_one_dim.json"), ("ESCALATE interaction_only", Fraction(2, 19)))
        self.assertEqual(run_doc(load_fx("scen_b_fragile_one_dim.json"))[0], "ESCALATE fragile")

    def test_odd_first_zero_indexed(self):
        m = {"items": [{"id": x, "arm": "a"} for x in "edcba"]}
        self.assertEqual([it["id"] for it in proto.ordered(m, "a", "odd_first")], list("bdace"))
        out = run_doc(load_fx("beh_odd_first_order.json"))
        self.assertTrue(out[1].startswith("baseline=A "))

    def test_sample_first_n(self):
        out = run_doc(load_fx("beh_sample_first_n.json"))
        self.assertEqual(out[1], "baseline=A cells=2 measured=1 unmeasured=0")
        self.assertEqual(out[2], "grid_flips=1/1 flip_rate=1")
        self.assertEqual(out[3], "reversals=1/1")

    def test_item_order_invariance(self):
        self.assertEqual(run_doc(load_fx("beh_json_order_reversed_b.json")), run_doc(load_fx("scen_b_fragile_one_dim.json")))

    def test_unmeasured_not_flips(self):
        doc = load_fx("beh_unmeasured_not_flip.json")
        out = run_doc(doc)
        self.assertEqual(out, oracle.lines(doc)[0])
        self.assertEqual(out[0], "HOLD unmeasured_cells")
        self.assertEqual(out[3], "reversals=n/a")


class TestDenyTemplate(unittest.TestCase):
    def test_table_is_fixed_ascii(self):
        codes = [c for _, cs in proto.PRECEDENCE for c in cs]
        self.assertEqual(len(codes), 26)
        self.assertEqual(sorted(codes), sorted(proto.DETAIL))
        for c, t in proto.DETAIL.items():
            self.assertTrue(t and all(32 <= ord(ch) < 127 for ch in t), c)
            self.assertNotIn("proto", t)

    def test_hostile_keys_single_ascii_line(self):
        names = [n for n in cases() if n.startswith("hostile_")]
        self.assertEqual(len(names), 56)
        for n in names:
            rc, so, se = cli(fx(n))
            code = cases()[n]["code"]
            self.assertEqual((rc, so, se), (2, b"", ("DENY %s: %s\n" % (code, proto.DETAIL[code])).encode()), n)

    def test_argv_cases(self):
        exp = ("DENY bad_argv: %s\n" % proto.DETAIL["bad_argv"]).encode()
        for argv in ([], ["check"], ["rank", "x"], ["check", "a", "b"], ["check", "missing\nDENY x"]):
            rc, so, se = cli(None, argv)
            if argv == ["check", "missing\nDENY x"]:
                self.assertEqual((rc, so, se), (2, b"", ("DENY io_error: %s\n" % proto.DETAIL["io_error"]).encode()))
            else:
                self.assertEqual((rc, so, se), (2, b"", exp), argv)

    def test_all_codes_reachable(self):
        seen = {e["code"] for e in cases().values() if "code" in e}
        seen |= {"bad_argv", "not_regular_file", "io_error", "bit_budget_exceeded"}
        self.assertEqual(seen, set(proto.DETAIL))


def readme_table():
    with open(os.path.join(HERE, "README.md")) as fh:
        text = fh.read()
    sec = text.split("## DENY precedence", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| (\d+) \| ([a-z]+) \| ([a-z0-9_, ]+) \|$", sec, re.M)
    return text, [(st, [c.strip() for c in cs.split(",")]) for _, st, cs in rows]


class TestPrecedence(unittest.TestCase):
    def test_readme_equals_code(self):
        text, rows = readme_table()
        self.assertEqual(rows, [(s, list(c)) for s, c in proto.PRECEDENCE])
        self.assertIn("top-level keys in schema order (" + ", ".join(proto.TOP) + ")", text)
        self.assertIn("dims in canonical order (" + ", ".join(proto.DIMS) + ")", text)

    def test_source_raise_order_equals_table(self):
        with open(os.path.join(HERE, "proto.py")) as fh:
            src = fh.read()
        order = []
        for c in re.findall(r'Deny\("([a-z0-9_]+)"\)', src):
            if c not in order:
                order.append(c)
        self.assertEqual(order, [c for _, cs in proto.PRECEDENCE for c in cs])

    def test_validate_stage_order(self):
        import inspect
        src = inspect.getsource(proto.validate)
        pos = [src.index(f) for f in ("check_shape", "check_syntax", "check_counts", "check_identity", "check_policy", "check_domain")]
        self.assertEqual(pos, sorted(pos))

    def test_domain_before_arithmetic(self):
        saved = proto.BIT_BUDGET
        proto.BIT_BUDGET = 3
        try:
            with self.assertRaises(proto.Deny) as cm:
                run_doc(load_fx("prec_domain_vs_arith.json"))
            self.assertEqual(cm.exception.code, "domain_error")
        finally:
            proto.BIT_BUDGET = saved


class TestCaps(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((proto.MAX_CELLS, proto.BIT_BUDGET), (4096, 32))

    def test_max_cells_lowered_edge(self):
        doc = proto.parse_text(json.dumps(load_fx("grid_3888_corner.json")))
        saved = proto.MAX_CELLS
        try:
            proto.MAX_CELLS = 3888
            proto.validate(doc)
            proto.MAX_CELLS = 3887
            with self.assertRaises(proto.Deny) as cm:
                proto.validate(doc)
            self.assertEqual(cm.exception.code, "grid_too_large")
        finally:
            proto.MAX_CELLS = saved

    def test_bit_budget_lowered(self):
        doc = load_fx("scen_a_robust.json")
        proto.STATS["max_bits"] = 0
        run_doc(doc)
        peak = proto.STATS["max_bits"]
        self.assertTrue(0 < peak <= 32)
        saved = proto.BIT_BUDGET
        try:
            for b in (3, peak - 1):
                proto.BIT_BUDGET = b
                with self.assertRaises(proto.Deny) as cm:
                    run_doc(doc)
                self.assertEqual(cm.exception.code, "bit_budget_exceeded")
            proto.BIT_BUDGET = peak
            run_doc(doc)
        finally:
            proto.BIT_BUDGET = saved

    def test_largest_accepted_grid_completes(self):
        if QUICK:
            self.skipTest("quick mode")
        rc, so, se = cli(fx("grid_4050_accepted.json"), timeout=300)
        self.assertIn(rc, (0, 1))
        self.assertEqual(se, b"")
        self.assertIn("cells=4050 ", so.decode())


if __name__ == "__main__":
    unittest.main()
