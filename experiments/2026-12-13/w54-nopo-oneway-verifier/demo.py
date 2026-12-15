"""w54 demo: prints transcript.md (python3 -B demo.py | cmp - transcript.md)."""
import io
import os
import sys
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nopo_gate as ng  # noqa: E402


def show(cmd, rel):
    out, err = io.StringIO(), io.StringIO()
    code = ng.main([cmd, os.path.join(HERE, "fixtures", rel)], out, err)
    print("$ python3 -B nopo_gate.py %s fixtures/%s" % (cmd, rel))
    print("~~~")
    sys.stdout.write(out.getvalue() + err.getvalue())
    print("~~~")
    print("exit %d" % code)
    print()


def main():
    print("# w54-nopo-oneway-verifier demo transcript")
    print()
    print("Toy only: invented rule cards, expected-value dynamics, exact shares on a 2^-64 grid.")
    print()
    print("## 1. Simulate: one-sided verifier vs a verifier with false negatives")
    print()
    show("simulate", "simulate/one_sided_scenario.json")
    show("simulate", "simulate/false_negative_verifier.json")
    show("simulate", "simulate/budget_breach.json")
    print("## 2. Promotion gate")
    print()
    for rel in ("gate/promote_unconfirmed.json", "gate/nopo_holds.json",
                "gate/no_support_batch.json", "gate/all_confirmed_or_retired.json"):
        show("gate", rel)
    print("## 3. Why holding matters: promoted shortcut share under (a) after n weak checks")
    print()
    print("Pool 1/10 genuine (falsify 0), 1/10 pure shortcut (0), 3/10 partial shortcut (1/2).")
    print()
    for n in (1, 3, 8):
        gen = Fraction(1, 10)
        sh = Fraction(1, 10) + Fraction(3, 10) * Fraction(1, 2) ** n
        print("- n=%d: shortcut share of promoted mass = %s" % (n, sh / (gen + sh)))
    print("- floor as n grows: 1/2 (pure shortcuts cannot be refuted by V)")
    print()
    print("## 4. A DENY")
    print()
    show("simulate", "deny/input_too_large-with_bom.json")


if __name__ == "__main__":
    main()
