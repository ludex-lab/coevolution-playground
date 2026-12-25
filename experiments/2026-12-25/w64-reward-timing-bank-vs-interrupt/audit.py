"""W64 informativeness audit (stdlib). Usage: python3 -I -B audit.py --out DIR
Audit seeds 30001..30400 (disjoint from calibration seeds 20001..20200).
Reports P(HELD|working) and P(HELD|random_open_null) for H1-H3.
--out must be a new empty folder, not this script's folder, inside it, or above it. Exit 0 done, 2 DENY."""
import os, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, H)
import reward_timing as R

FIRST, LAST = 30001, 30400

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage audit.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep) or (
        os.path.lexists(out) and (not os.path.isdir(out) or os.listdir(out))
    ):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    w = [0, 0, 0]; nl = [0, 0, 0]; s_ok = [0, 0, 0]; N = 0
    for seed in range(FIRST, LAST + 1):
        runs = R.gen_runs(seed, R.DEFAULTS["runs"])
        pn = R.sim_arm(runs, "pause_now", seed, R.DEFAULTS["h_crit"])
        bo = R.sim_arm(runs, "bank_only", seed, R.DEFAULTS["h_crit"])
        bm = R.sim_arm(runs, "bank_manual", seed, R.DEFAULTS["h_crit"])
        ro = R.sim_arm(runs, "random_open", seed, R.DEFAULTS["h_crit"])
        rob = R.sim_arm(runs, "random_open", seed, R.DEFAULTS["h_crit"], salt=0x13131313)
        s_ok[0] += (bo["mid_int"] == 0)
        s_ok[1] += (pn["delay"] == 0)
        s_ok[2] += all(x["earned"] == x["spent"] + x["unspent_dead"] for x in (pn, bo, bm, ro, rob))
        hw = [
            bm["clear"] - bo["clear"] >= R.H1_BOUND,
            bm["clear"] - ro["clear"] >= R.H2_BOUND,
            R.gain_per_int(bm, bo) >= R.H3_BOUND,
        ]
        hn = [
            ro["clear"] - bo["clear"] >= R.H1_BOUND,
            rob["clear"] - ro["clear"] >= R.H2_BOUND,
            R.gain_per_int(ro, bo) >= R.H3_BOUND,
        ]
        for k in range(3):
            w[k] += hw[k]; nl[k] += hn[k]
        N += 1
    L = ["audit seeds %d..%d n=%d primary_null=random_open" % (FIRST, LAST, N)]
    for k, name in enumerate(("S1", "S2", "S3")):
        L.append("%s sanity_held=%d/%d" % (name, s_ok[k], N))
    for k, name in enumerate(("H1", "H2", "H3")):
        L.append("%s P(HELD|working)=%d/%d P(HELD|random_open_null)=%d/%d" % (name, w[k], N, nl[k], N))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "audit.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
