import json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
SCEN = {"b0_no_cites": 1, "s1_healthy_balanced": 0, "s2_growth_no_sunset": 1,
        "s3_growth_with_sunset": 0, "s4_hold_window_open": 1, "s5_hold_unmeasured": 1,
        "s6_expired_on_expiry_escalate": 1, "s7_label_order": 1,
        "s8_retire_live_review": 1, "s9_proforma_cites": 0}
DENY = {"deny_week_order": "week_order", "deny_grid_1025": "grid_too_large",
        "deny_id_reused": "id_reused", "deny_bom": "bom_rejected", "deny_bool_week": "bad_type",
        "deny_dual_week_order_and_add_active": "week_order",
        "deny_dual_add_active_and_id_reused": "domain_error",
        "deny_dual_registry_dup_and_unknown_caretaker": "duplicate_id",
        "deny_dual_unk_and_miss": "unknown_key", "deny_dual_miss_and_type": "missing_field",
        "deny_dual_unknown_caretaker_and_bad_kind": "unknown_caretaker"}


def run(name):
    return subprocess.run([sys.executable, "-B", os.path.join(RAW, "proto.py"),
                           os.path.join(RAW, "fixtures", name + ".json")],
                          capture_output=True, text=True)


class Scenarios(unittest.TestCase):
    def test_pinned_parity_and_exit(self):
        for name, code in SCEN.items():
            with self.subTest(name=name):
                r = run(name)
                self.assertEqual(r.returncode, code)
                with open(os.path.join(RAW, "pinned", name + ".out"), encoding="utf-8") as fh:
                    self.assertEqual(r.stdout, fh.read())

    def test_label_order(self):
        lines = [l for l in run("s7_label_order").stdout.splitlines() if l.startswith("caretaker ")]
        self.assertEqual([l.split()[1] for l in lines], ["C1", "C2", "C3"])


class Deny(unittest.TestCase):
    def test_deny_codes(self):
        for name, code in DENY.items():
            with self.subTest(name=name):
                r = run(name)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, "")
                self.assertEqual(len(r.stderr.splitlines()), 1)
                self.assertEqual(r.stderr.split(":")[0], "DENY " + code)

    def test_grid_cap_minus_one_runs(self):
        r = run("cap_grid_under")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(r.stdout.encode()), 2836)


if __name__ == "__main__":
    unittest.main()
