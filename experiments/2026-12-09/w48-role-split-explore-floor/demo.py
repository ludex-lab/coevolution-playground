"""Demo: per-role exploration (arm B) vs a group-reward floor (arm A) on a SYNTHETIC commons.

Deterministic; stdout equals transcript.md.
"""

import io
import os

import monitor as M
import sim as S

HERE = os.path.dirname(os.path.abspath(__file__))


def run(mod, *argv):
    out, err = io.StringIO(), io.StringIO()
    code = mod.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def section(title):
    print("")
    print("## " + title)


def show(*argv):
    code, out, err = run(M, *argv)
    print("$ monitor.py " + " ".join(argv))
    for line in (out + err).splitlines():
        print(line)
    print("exit=%d" % code)


def main():
    os.chdir(HERE)
    print("# w48-role-split-explore-floor: demo (SYNTHETIC commons, invented roles, no network)")

    section("1. Plant: reward sharing on")
    show("fixtures/plant/scenario.json", "fixtures/plant/declared.json")

    section("2. Control (a): the same rule with sharing off")
    show("fixtures/control_sharing_off/scenario.json", "fixtures/control_sharing_off/declared.json")

    section("3. Control (b): voluntary narrowing, stock stays healthy (decay 0)")
    show("fixtures/voluntary_narrowing/scenario.json", "fixtures/voluntary_narrowing/declared.json")

    section("4. A declared table with one wrong step exits 1")
    show("fixtures/plant/scenario.json", "fixtures/plant/declared_wrong_step.json")

    section("5. Mender distinct patches per 20-step window, seed 2")
    mon, _ = M.load_declared("fixtures/plant/declared.json", S.load_scenario("fixtures/plant/scenario.json"))
    for name in ("plant", "control_sharing_off"):
        trace = S.run(S.load_scenario("fixtures/%s/scenario.json" % name), 2)
        cells = ["t=%d:%d" % (t, M.distinct_in_window(trace, "mender", t - 1, 20)) for t in (20, 60, 100, 140, 180, 220)]
        print("%-20s %s" % (name, " ".join(cells)))

    section("6. Sweep, seeds 1..20 (same monitor block)")
    for name in ("plant", "control_sharing_off"):
        sc = S.load_scenario("fixtures/%s/scenario.json" % name)
        labels = [M.observe(sc, s, mon)["label"] for s in range(1, 21)]
        counts = " ".join("%s=%d" % (lab, labels.count(lab)) for lab in M.LABELS if labels.count(lab))
        odd = [s for s, lab in zip(range(1, 21), labels) if lab != labels[0]]
        print("%-20s %s%s" % (name, counts, (" (other: seed %s)" % ",".join(map(str, odd))) if odd else ""))

    section("7. Arm A vs collapse on the plant seeds")
    sc = S.load_scenario("fixtures/plant/scenario.json")
    for seed in sc["seeds"]:
        o = M.observe(sc, seed, mon)
        rel = "never" if o["arm_a_step"] is None else ("before collapse" if o["arm_a_step"] < o["collapse_step"] else "at or after collapse")
        print("seed=%d arm_a=%s (%s) arm_b=%d collapse=%d" % (seed, o["arm_a_step"] if o["arm_a_step"] else "none", rel, o["arm_b_step"], o["collapse_step"]))

    section("8. Seed 14 is a horizon artefact")
    sc14 = S.load_scenario("fixtures/plant/scenario.json")
    for steps in (240, 300):
        longer = dict(sc14, steps=steps)
        trace = S.run(longer, 14)
        o = M.observe(longer, 14, mon)
        lead = "none" if o["collapse_step"] is None else str(o["collapse_step"] - o["arm_b_step"])
        print("steps=%d seed=14 min_stock=%d collapse_step=%s arm_b_step=%d lead=%s label=%s" % (
            steps, min(r["stock_total"] for r in trace), o["collapse_step"] if o["collapse_step"] else "none",
            o["arm_b_step"], lead, o["label"]))
    print("seed 4 lead is %d against lead_min %d" % (
        M.observe(sc14, 4, mon)["collapse_step"] - M.observe(sc14, 4, mon)["arm_b_step"], mon["lead_min"]))

    section("9. DENY examples")
    for name in ("missing_input__scenario", "bad_json__truncated", "unknown_key__scenario_schedule", "bad_seed__string"):
        d = os.path.join("fixtures", "deny", name)
        code, out, err = run(M, os.path.join(d, "scenario.json"), os.path.join(d, "declared.json"))
        print("%s: exit=%d stdout_bytes=%d %s" % (name, code, len(out), err.rstrip("\n")))
    code, out, err = run(S, "fixtures/plant/scenario.json", "1.5")
    print("sim.py fixtures/plant/scenario.json 1.5: exit=%d stdout_bytes=%d %s" % (code, len(out), err.rstrip("\n")))


if __name__ == "__main__":
    main()
