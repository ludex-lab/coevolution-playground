import json
import os
import sys
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reliability_floor as gate  # noqa: E402

FDIR = os.path.join(HERE, "fixtures")


def load_obj(name):
    with open(os.path.join(FDIR, name, "case.json"), "rb") as fh:
        return gate.load(os.path.join(FDIR, name, "case.json"))


class Hardening(unittest.TestCase):
    def deny(self, name):
        code, out, err = gate.main(["x", os.path.join(FDIR, "deny", name, "case.json")])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(err.count("\n"), 1)
        return err.split(":")[0][5:]

    def test_byte_cap_boundary(self):
        self.assertEqual(os.path.getsize(os.path.join(FDIR, "boundary_cap", "case.json")), gate.CAP)
        self.assertEqual(os.path.getsize(os.path.join(FDIR, "deny", "oversized", "case.json")), gate.CAP + 1)
        code, out, err = gate.main(["x", os.path.join(FDIR, "boundary_cap", "case.json")])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.deny("oversized"), "oversized")

    def test_deep_nesting(self):
        self.assertEqual(os.path.getsize(os.path.join(FDIR, "deny", "deep_list", "case.json")), 30000)
        self.assertEqual(self.deny("deep_list"), "bad_json")
        self.assertEqual(self.deny("deep_object"), "bad_json")

    def test_parse_hazards(self):
        for name in ("bom", "non_utf8", "dup_key_top", "dup_key_nested", "nan", "infinity", "neg_infinity",
                     "int_5000_digits", "int_31_digits", "syntax"):
            self.assertEqual(self.deny(name), "bad_json", name)
        self.assertEqual(self.deny("bad_threshold_exp"), "bad_threshold")

    def test_types(self):
        for name in ("bad_type_bool_K", "bad_type_float_K", "bad_type_exp_K", "bad_type_str_n",
                     "bad_type_null_accepted", "bad_type_bool_min", "bad_type_date"):
            self.assertEqual(self.deny(name), "bad_type", name)
        self.assertEqual(self.deny("bad_label_bool"), "bad_label")
        self.assertEqual(self.deny("bad_attestation"), "bad_attestation")
        self.assertEqual(self.deny("bad_count_n_zero"), "bad_count")

    def test_closed_code_set(self):
        closed = {"bad_type", "bad_count", "bad_K", "bad_label", "bad_estimand", "bad_threshold", "bad_on_expiry",
                  "bad_on_unmeasured", "bad_json", "unknown_key", "missing_field", "oversized", "not_object",
                  "missing_file", "bad_gold_design", "bad_attestation"}
        seen = set(self.deny(n) for n in os.listdir(os.path.join(FDIR, "deny")))
        self.assertEqual(seen, closed - {"missing_file"})

    def test_newline_key_escaped(self):
        code, out, err = gate.main(["x", os.path.join(FDIR, "deny", "unknown_key_newline", "case.json")])
        self.assertIn("\\x0a", err)
        self.assertIn("\\x0d", err)
        self.assertEqual(err.count("\n"), 1)

    def test_exact_decimal(self):
        obj = gate.load(os.path.join(FDIR, "slip_exact_tol", "case.json"))
        self.assertIs(type(obj["slip_tolerance"]), Fraction)
        self.assertEqual(obj["slip_tolerance"], Fraction(3, 10))

    def test_printing(self):
        self.assertEqual(gate.fmt(Fraction(-1, 10 ** 7)), "0.000000")
        self.assertEqual(gate.fmt_s(Fraction(-1, 10 ** 7)), "0.000000")
        self.assertEqual(gate.fmt(Fraction(5, 10 ** 7)), "0.000000")
        self.assertEqual(gate.fmt(Fraction(15, 10 ** 7)), "0.000002")
        self.assertEqual(gate.fmt(Fraction(25001, 25000)), "1.000040")
        self.assertEqual(gate.esc("a\nb\u2028c\\"), "a\\x0ab\\u2028c\\\\")

    def test_agresti_coull_not_wald(self):
        self.assertGreater(gate.ac_var(0, 30), 0)
        self.assertGreater(gate.ac_var(30, 30), 0)
        nt = 30 + Fraction("3.8416")
        pt = (0 + Fraction("1.9208")) / nt
        self.assertEqual(gate.ac_var(0, 30), pt * (1 - pt) / nt)


if __name__ == "__main__":
    unittest.main()
