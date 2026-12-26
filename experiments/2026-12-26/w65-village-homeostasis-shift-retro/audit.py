"""W65 informativeness audit (stdlib). Usage: python3 -I -B audit.py --out DIR
Audit seeds 30001..30400 (disjoint from calibration seeds 20001..20200).
Reports P(HELD|working) and P(HELD|stationary_null) for H1-H3 and sanity rates S1-S3.
--out must be a new or existing empty non-symlink folder outside the script folder. Exit 0 done, 2 DENY."""
import os
import sys
from fractions import Fraction

sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)
import homeostasis_retro as R

FIRST, LAST = 30001, 30400


def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage audit.py --out DIR\n")
        return 2
    out = argv[1]
    try:
        R.validate_out_dir(out, H)
    except R.Deny as d:
        sys.stderr.write("DENY %s: %s\n" % (d.code, d.detail))
        return 2
    w = [0, 0, 0]
    nl = [0, 0, 0]
    s_ok = [0, 0, 0]
    total = 0
    h_alarm = R.DEFAULTS["h_alarm"]
    const_s = [R.P0] * R.DAYS
    drop_s = [R.P0] * R.SHIFT_DAY + [Fraction(0)] * (R.DAYS - R.SHIFT_DAY)
    dc0, _, _ = R.detect_cusum(const_s, h_alarm)
    da0, _ = R.detect_cumavg(const_s)
    drop_day, _, _ = R.detect_cusum(drop_s, h_alarm)
    s2_ok = dc0 is None and da0 is None
    s3_ok = drop_day is not None and R.SHIFT_DAY + 1 >= drop_day
    for seed in range(FIRST, LAST + 1):
        sh = R.gen_streams(seed, R.DEFAULTS["streams"], True)
        st = R.gen_streams(seed ^ 0x5A5A5A5A, R.DEFAULTS["streams"], False)
        rsh = R.eval_arm(sh, h_alarm)
        rst = R.eval_arm(st, h_alarm)
        s_ok[0] += rsh["all_nonneg"] and rst["all_nonneg"]
        s_ok[1] += s2_ok
        s_ok[2] += s3_ok
        hw = [
            rsh["c_post"] >= R.H1_BOUND,
            rsh["c_post"] - rsh["a_post"] >= R.H2_BOUND,
            rsh["c_early"] - rsh["a_early"] >= R.H3_BOUND,
        ]
        hn = [
            rst["c_post"] >= R.H1_BOUND,
            rst["c_post"] - rst["a_post"] >= R.H2_BOUND,
            rst["c_early"] - rst["a_early"] >= R.H3_BOUND,
        ]
        for k in range(3):
            w[k] += hw[k]
            nl[k] += hn[k]
        total += 1
    lines = ["audit seeds %d..%d n=%d primary_null=stationary_null" % (FIRST, LAST, total)]
    for k, name in enumerate(("S1", "S2", "S3")):
        lines.append("%s sanity_held=%d/%d" % (name, s_ok[k], total))
    for k, name in enumerate(("H1", "H2", "H3")):
        lines.append(
            "%s P(HELD|working)=%d/%d P(HELD|stationary_null)=%d/%d"
            % (name, w[k], total, nl[k], total)
        )
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "audit.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
