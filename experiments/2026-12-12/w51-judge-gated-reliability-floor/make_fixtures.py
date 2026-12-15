#!/usr/bin/env python3
"""Write every fixture under fixtures/ from the count tables below (deterministic).

Usage: python3 -B make_fixtures.py [OUT_DIR]   (default: fixtures next to this file)
Each fixture dir holds case.json and expected.txt (exit code, then stdout or stderr).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reliability_floor as gate  # noqa: E402


class Raw(str):
    """A JSON number literal written verbatim."""


def dump(o):
    if isinstance(o, Raw):
        return str(o)
    if o is True:
        return "true"
    if o is False:
        return "false"
    if o is None:
        return "null"
    if isinstance(o, int):
        return str(o)
    if isinstance(o, str):
        out = ['"']
        for ch in o:
            if ch == '"' or ch == "\\":
                out.append("\\" + ch)
            elif ord(ch) < 0x20:
                out.append("\\u%04x" % ord(ch))
            else:
                out.append(ch)
        out.append('"')
        return "".join(out)
    if isinstance(o, list):
        return "[" + ",".join(dump(v) for v in o) + "]"
    if isinstance(o, dict):
        return "{" + ", ".join(dump(k) + ": " + dump(o[k]) for k in sorted(o)) + "}"
    raise TypeError(type(o).__name__)


def pairs(n1, x1, n0, x0):
    return [[1, 1]] * x1 + [[0, 1]] * (n1 - x1) + [[1, 0]] * x0 + [[0, 0]] * (n0 - x0)


def case(N, A, n1, x1, n0, x0, K=1, K_cal=None, design="random_subsample", attested=True,
         floor="0.5", tol="0.05", mpc=30):
    return {"estimand": "item_fixed", "K": K, "gated": {"accepted": A, "n": N},
            "gold_design": design,
            "calibration": {"K_cal": K if K_cal is None else K_cal, "judge_id": "toy-judge-a",
                            "gold_source": "hand-labelled sample of the same gated items",
                            "calibrated_on": "2026-12-10",
                            "attested_random_or_stratified_from_gated": attested,
                            "pairs": pairs(n1, x1, n0, x0)},
            "j_floor": Raw(floor), "min_per_class": mpc, "slip_tolerance": Raw(tol),
            "on_expiry": "HOLD", "on_unmeasured": "HOLD"}


def text(c):
    return (dump(c) + "\n").encode("utf-8")


H = dict(N=20000, A=12200, n1=1200, x1=1140, n0=800, x0=80)  # pi=0.6 Se=0.95 Sp=0.90 K=1
NORMAL = [
    # name, case, expected verdict line
    ("healthy_k1", case(**H), "verdict HEALTHY"),
    ("inflated_k3", case(20000, 14167, 1200, 1200, 800, 217, K=3), "verdict ESCALATE reported_rate_biased"),
    ("deflated_strict", case(20000, 8756, 1200, 875, 800, 1, K=3), "verdict HOLD gold_mean_disagrees"),
    ("below_floor_k3", case(10000, 9929, 600, 600, 400, 389, K=3), "verdict HOLD below_reliability_floor"),
    ("inverted_k1", case(10000, 4200, 600, 180, 400, 240), "verdict ESCALATE inverted_gate"),
    ("inverted_k3", case(10000, 7686, 600, 394, 400, 374, K=3), "verdict ESCALATE inverted_gate"),
    ("j_zero", case(1000, 500, 100, 50, 100, 50), "verdict HOLD slip_inconclusive"),
    ("j_sign_unresolved", case(1000, 500, 40, 20, 40, 22), "verdict HOLD j_sign_unresolved"),
    ("floor_hat_above", case(4000, 2000, 200, 180, 200, 76), "verdict HOLD below_reliability_floor"),
    ("floor_hat_below", case(4000, 2000, 200, 180, 200, 81), "verdict HOLD below_reliability_floor"),
    ("floor_lb_clears", case(20000, 13500, 2000, 1900, 2000, 800), "verdict HOLD gold_mean_disagrees"),
    ("pos_min_minus", case(20000, 1400, 29, 28, 400, 20), "verdict HOLD gold_too_small"),
    ("pos_min", case(20000, 1400, 30, 29, 400, 20), None),
    ("pos_min_plus", case(20000, 1400, 31, 30, 400, 20), None),
    ("neg_min_minus", case(20000, 18600, 400, 380, 29, 1), "verdict HOLD gold_too_small"),
    ("neg_min", case(20000, 18600, 400, 380, 30, 1), None),
    ("neg_min_plus", case(20000, 18600, 400, 380, 31, 1), None),
    ("gold_n1_zero", case(1000, 500, 0, 0, 100, 10), "verdict HOLD gold_class_empty"),
    ("gold_n0_zero", case(1000, 500, 100, 90, 0, 0), "verdict HOLD gold_class_empty"),
    ("k_mismatch_low", case(K=3, K_cal=1, **H), "verdict HOLD calibration_not_at_gate_K"),
    ("k_mismatch_high", case(K=1, K_cal=3, **H), "verdict HOLD calibration_not_at_gate_K"),
    ("unattested", case(attested=False, **H), "verdict HOLD calibration_unattested"),
    ("stratified_far", case(20000, 4600, 1000, 950, 1000, 50, design="class_stratified"), "verdict HEALTHY"),
    ("stratified_below_floor", case(4000, 2000, 200, 180, 200, 76, design="class_stratified"), "verdict HOLD below_reliability_floor"),
    ("q_hat_zero", case(20000, 9000, 500, 450, 500, 0), None),
    ("q_hat_one", case(20000, 11000, 500, 500, 500, 50), None),
    ("se_zero", case(1000, 50, 100, 0, 100, 10), "verdict ESCALATE inverted_gate"),
    ("sp_zero", case(1000, 900, 100, 80, 100, 100), "verdict ESCALATE inverted_gate"),
    ("pi_hat_zero", case(20000, 1000, 1000, 950, 1000, 50, design="class_stratified"), None),
    ("pi_hat_one", case(20000, 19000, 1000, 950, 1000, 50, design="class_stratified"), None),
    ("n_gold_30", case(1000, 500, 15, 14, 15, 1, mpc=15), None),
    ("n_gold_60", case(1000, 500, 30, 28, 30, 2), None),
    ("clipped_rg", case(250000, 237509, 2000, 1900, 2000, 100), "verdict HOLD clipped_estimate"),
    ("slip_exact_tol", case(1000, 700, 40, 24, 60, 27, tol="0.3"), "verdict HOLD below_reliability_floor"),
]


def deny_cases():
    b = case(**H)
    out = []

    def put(name, value, code):
        out.append((name, value if isinstance(value, bytes) else text(value), code))

    def edit(fn):
        c = case(**H)
        fn(c)
        return c
    put("not_object", b"[1]\n", "not_object")
    put("unknown_key", edit(lambda c: c.update({"extra": 1})), "unknown_key")
    put("unknown_key_newline", edit(lambda c: c.update({"bad\nkey\r": 1})), "unknown_key")
    put("missing_field", edit(lambda c: c.pop("j_floor")), "missing_field")
    put("missing_nested", edit(lambda c: c["calibration"].pop("judge_id")), "missing_field")
    put("bad_estimand", edit(lambda c: c.update({"estimand": "superpopulation"})), "bad_estimand")
    put("bad_K_zero", edit(lambda c: c.update({"K": 0})), "bad_K")
    put("bad_K_17", edit(lambda c: c.update({"K": 17})), "bad_K")
    put("bad_K_cal_17", edit(lambda c: c["calibration"].update({"K_cal": 17})), "bad_K")
    put("bad_type_bool_K", edit(lambda c: c.update({"K": True})), "bad_type")
    put("bad_type_float_K", edit(lambda c: c.update({"K": Raw("3.0")})), "bad_type")
    put("bad_type_exp_K", edit(lambda c: c.update({"K": Raw("1e1")})), "bad_type")
    put("bad_type_str_n", edit(lambda c: c["gated"].update({"n": "100"})), "bad_type")
    put("bad_type_null_accepted", edit(lambda c: c["gated"].update({"accepted": None})), "bad_type")
    put("bad_type_bool_min", edit(lambda c: c.update({"min_per_class": True})), "bad_type")
    put("bad_type_date", edit(lambda c: c["calibration"].update({"calibrated_on": "2026-13-01"})), "bad_type")
    put("bad_count_n_zero", edit(lambda c: c["gated"].update({"n": 0, "accepted": 0})), "bad_count")
    put("bad_count_accepted_over", edit(lambda c: c["gated"].update({"accepted": 20001})), "bad_count")
    put("bad_count_gold_over_n", edit(lambda c: c["gated"].update({"n": 5, "accepted": 1})), "bad_count")
    put("bad_count_no_pairs", edit(lambda c: c["calibration"].update({"pairs": []})), "bad_count")
    put("bad_count_4001_pairs", edit(lambda c: c["calibration"].update({"pairs": pairs(2001, 1000, 2000, 100)})), "bad_count")
    put("bad_label_two", edit(lambda c: c["calibration"].update({"pairs": [[1, 2]]})), "bad_label")
    put("bad_label_bool", edit(lambda c: c["calibration"].update({"pairs": [[True, 1]]})), "bad_label")
    put("bad_label_triple", edit(lambda c: c["calibration"].update({"pairs": [[1, 1, 1]]})), "bad_label")
    put("bad_threshold_exp", edit(lambda c: c.update({"slip_tolerance": Raw("1e999999")})), "bad_threshold")
    put("bad_threshold_floor_zero", edit(lambda c: c.update({"j_floor": Raw("0")})), "bad_threshold")
    put("bad_threshold_floor_big", edit(lambda c: c.update({"j_floor": Raw("1.5")})), "bad_threshold")
    put("bad_threshold_tol_neg", edit(lambda c: c.update({"slip_tolerance": Raw("-0.1")})), "bad_threshold")
    put("bad_threshold_min_zero", edit(lambda c: c.update({"min_per_class": 0})), "bad_threshold")
    put("bad_on_expiry", edit(lambda c: c.update({"on_expiry": "WAIT"})), "bad_on_expiry")
    put("bad_on_unmeasured", edit(lambda c: c.update({"on_unmeasured": "DENY"})), "bad_on_unmeasured")
    put("bad_gold_design", edit(lambda c: c.update({"gold_design": "convenience"})), "bad_gold_design")
    put("bad_attestation", edit(lambda c: c["calibration"].update({"attested_random_or_stratified_from_gated": "yes"})), "bad_attestation")
    put("bom", b"\xef\xbb\xbf" + text(b), "bad_json")
    put("non_utf8", text(b).replace(b"toy-judge-a", b"toy-judge-\xff"), "bad_json")
    put("dup_key_top", text(b).replace(b'{"K": 1,', b'{"K": 1, "K": 1,', 1), "bad_json")
    put("dup_key_nested", text(b).replace(b'{"accepted": 12200,', b'{"accepted": 12200, "accepted": 1,', 1), "bad_json")
    put("nan", edit(lambda c: c.update({"j_floor": Raw("NaN")})), "bad_json")
    put("infinity", edit(lambda c: c.update({"j_floor": Raw("Infinity")})), "bad_json")
    put("neg_infinity", edit(lambda c: c.update({"slip_tolerance": Raw("-Infinity")})), "bad_json")
    put("int_5000_digits", edit(lambda c: c.update({"K": Raw("1" + "0" * 4999)})), "bad_json")
    put("int_31_digits", edit(lambda c: c["gated"].update({"n": Raw("1" + "0" * 30)})), "bad_json")
    put("deep_list", b"[" * 30000, "bad_json")
    put("deep_object", b'{"a":' * 12000, "bad_json")
    put("syntax", b'{"K":', "bad_json")
    put("oversized", text(b)[:-1] + b" " * (gate.CAP + 1 - len(text(b))) + b"\n", "oversized")
    return out


def render(path):
    code, out, err = gate.main(["reliability_floor.py", path])
    return ("exit=%d\n" % code) + (out if code != 2 else err)


def write(root):
    index = []
    for name, c, want in NORMAL:
        d = os.path.join(root, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "case.json"), "wb") as fh:
            fh.write(text(c))
        exp = render(os.path.join(d, "case.json"))
        last = exp.rstrip("\n").split("\n")[-1]
        if want is not None and last != want:
            print("MISMATCH %s: got %r want %r" % (name, last, want))
        with open(os.path.join(d, "expected.txt"), "w", encoding="utf-8") as fh:
            fh.write(exp)
        index.append("%s\t%s" % (name, last))
    d = os.path.join(root, "boundary_cap")
    os.makedirs(d, exist_ok=True)
    t = text(case(**H))
    with open(os.path.join(d, "case.json"), "wb") as fh:
        fh.write(t[:-1] + b" " * (gate.CAP - len(t)) + b"\n")
    exp = render(os.path.join(d, "case.json"))
    with open(os.path.join(d, "expected.txt"), "w", encoding="utf-8") as fh:
        fh.write(exp)
    index.append("boundary_cap\t%s" % exp.rstrip("\n").split("\n")[-1])
    for name, data, code in deny_cases():
        d = os.path.join(root, "deny", name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "case.json"), "wb") as fh:
            fh.write(data)
        exp = render(os.path.join(d, "case.json"))
        if not exp.startswith("exit=2\nDENY %s: " % code) or exp.count("\n") != 2:
            raise SystemExit("deny fixture %s: got %r want %s" % (name, exp[:120], code))
        with open(os.path.join(d, "expected.txt"), "w", encoding="utf-8") as fh:
            fh.write(exp)
        index.append("deny/%s\tDENY %s" % (name, code))
    with open(os.path.join(root, "INDEX.tsv"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(index) + "\n")
    return len(index)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fixtures")
    print("fixtures written: %d" % write(root))
