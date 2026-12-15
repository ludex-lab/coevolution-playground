"""w55 demo: prints transcript.md (python3 -B demo.py | cmp - transcript.md)."""
import io
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import targeted_review as tr  # noqa: E402


def show(cmd, rel):
    out, err = io.StringIO(), io.StringIO()
    code = tr.main([cmd, os.path.join(HERE, "fixtures", rel)], out, err)
    print("$ python3 -B targeted_review.py %s fixtures/%s" % (cmd, rel))
    print("~~~")
    sys.stdout.write(out.getvalue() + err.getvalue())
    print("~~~")
    print("exit %d" % code)
    print()


def main():
    print("# w55-acorn-targeted-review demo transcript")
    print()
    print("Toy only: one cohort rate on a finite grid, exact fractions, quadratic targeted gain (EIG surrogate).")
    print("A run's verdict is its final state after the stop rule (stop_on_decision false spends every review).")
    print()
    print("## 1. Scenario A: target_vr decides in 2 reviews; max_score and random_lcg stay HOLD after 5")
    print()
    show("simulate", "scenarios/scen_A_beats_baselines.json")
    print("## 2. Scenario B: decision target vs rate-estimation target (stop_on_decision false)")
    print()
    show("simulate", "scenarios/scen_B_boundary.json")
    print("## 3. Scenario C: ring_cap 1 binds")
    print()
    show("simulate", "scenarios/scen_C_ringcap1.json")
    print("## 4. Rank on A: static plan for today (equal exact gains, lowest index first)")
    print()
    show("rank", "scenarios/rank_A_target.json")
    print("## 5. Top line: HOLD-top and policies_disagree")
    print()
    show("simulate", "scenarios/hold_top_A_budget1.json")
    show("simulate", "scenarios/policies_disagree_witness.json")
    print("## 6. stop_on_decision false: a decided state ends as HOLD")
    print()
    show("simulate", "stop/revert_true.json")
    show("simulate", "stop/revert_to_hold_false.json")
    print("## 7. A DENY (fixed template, the key text is not echoed)")
    print()
    show("simulate", "echo/duplicate_key-newline.json")


if __name__ == "__main__":
    main()
