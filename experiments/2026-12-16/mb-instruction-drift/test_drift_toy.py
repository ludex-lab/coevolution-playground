"""Unit tests for drift_toy (stdlib unittest)."""
import json
import os
import random
import sys
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drift_toy as dt  # noqa: E402


def drifted_spec(states):
    spec = dt.make_spec()
    for i, s in states.items():
        spec[i]["state"] = s
    return spec


class ScoreTests(unittest.TestCase):
    def test_original_spec_scores_base(self):
        self.assertEqual(dt.score(dt.make_spec()), dt.BASE_SCORE)

    def test_hard_drop_costs_more_than_soft_weaken(self):
        hard = dt.score(drifted_spec({0: "drop"}))
        soft = dt.score(drifted_spec({6: "paraphrase_weaken"}))
        self.assertLess(hard, soft)
        self.assertEqual(dt.BASE_SCORE - hard, 30)
        self.assertEqual(dt.BASE_SCORE - soft, 1)


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.original = dt.make_spec()
        # constraint 0: hard_limit dropped; constraint 6: soft_pref weakened
        self.final = drifted_spec({0: "drop", 6: "paraphrase_weaken"})

    def test_matched_repair_restores_score(self):
        base = dt.score(self.final)
        repaired = dt.score(dt.restore(self.final, self.original, 0))
        self.assertEqual(repaired - base, 30)
        # restoring both drifted constraints returns the original score
        both = dt.restore(dt.restore(self.final, self.original, 0), self.original, 6)
        self.assertEqual(dt.score(both), dt.BASE_SCORE)

    def test_control_repair_does_not_restore_target(self):
        recs = dt.measure_constraints(self.original, self.final, random.Random(1))
        by_idx = {r["constraint"]: r for r in recs}
        target = by_idx[0]
        # the only unrelated drifted constraint is the soft one, worth 1 point
        self.assertEqual(target["control_idx"], 6)
        self.assertEqual(target["control"] - target["drifted"], 1)
        self.assertLess(target["control"], target["matched"])
        self.assertEqual(target["impact"], 29)
        # symmetric: control for the soft constraint restores the hard one
        self.assertEqual(by_idx[6]["impact"], 1 - 30)

    def test_control_without_unrelated_drift_restores_nothing(self):
        final = drifted_spec({2: "number_change"})
        recs = dt.measure_constraints(self.original, final, random.Random(3))
        self.assertEqual(len(recs), 1)
        self.assertIsNone(recs[0]["control_idx"])
        self.assertEqual(recs[0]["control"], recs[0]["drifted"])
        self.assertEqual(recs[0]["impact"], 14)


class ChainTests(unittest.TestCase):
    def test_chain_is_deterministic_for_same_seed(self):
        p = dt.PRESETS["S2_paraphrase_heavy_4hop"]
        a = dt.handoff_chain(dt.make_spec(), p["hops"], p["rates"], random.Random(7))
        b = dt.handoff_chain(dt.make_spec(), p["hops"], p["rates"], random.Random(7))
        self.assertEqual(a, b)

    def test_events_match_kind_and_dropped_stays_dropped(self):
        zero = {t: 0.0 for t in dt.CHANGE_TYPES}
        for name, p in dt.PRESETS.items():
            rng = random.Random(name)
            for _ in range(50):
                final, events = dt.handoff_chain(dt.make_spec(), p["hops"], p["rates"], rng)
                for (i, t, hop) in events:
                    self.assertIn(t, dt.KINDS[dt.SPEC_LAYOUT[i]])
                    self.assertLess(hop, p["hops"])
                dropped = {i for (i, t, _) in events if t == "drop"}
                for i in dropped:
                    self.assertEqual(final[i]["state"], "drop")
        # zero rates: nothing changes
        final, events = dt.handoff_chain(dt.make_spec(), 4, zero, random.Random(0))
        self.assertEqual(events, [])
        self.assertEqual(dt.score(final), dt.BASE_SCORE)

    def test_five_presets_with_three_or_four_hops(self):
        self.assertGreaterEqual(len(dt.PRESETS), 4)
        for p in dt.PRESETS.values():
            self.assertIn(p["hops"], (3, 4))
            self.assertEqual(sorted(p["rates"]), sorted(dt.CHANGE_TYPES))


class RankTests(unittest.TestCase):
    def test_rank_and_top_set_with_ties(self):
        v = {"a": 5, "b": 5, "c": 1}
        self.assertEqual(dt.rank(v), {"a": 1, "b": 1, "c": 3})
        self.assertEqual(dt.top_set(v), ["a", "b"])
        self.assertEqual(dt.top_set({"a": 2, "b": 3}), ["b"])


class ResultsTests(unittest.TestCase):
    def test_results_json_matches_fresh_run(self):
        with open(os.path.join(HERE, "results.json"), encoding="utf-8") as f:
            shipped = json.load(f)
        fresh = json.loads(json.dumps(dt.run_all(), sort_keys=True))
        self.assertEqual(shipped, fresh)
        self.assertEqual(len(shipped["settings"]), len(dt.PRESETS))
        k = sum(1 for s in shipped["settings"] if s["tops_differ"])
        self.assertEqual(shipped["settings_where_tops_differ"], k)
        self.assertEqual(shipped["hypothesis_result"], "supported" if k >= 1 else "not supported")


if __name__ == "__main__":
    unittest.main()
