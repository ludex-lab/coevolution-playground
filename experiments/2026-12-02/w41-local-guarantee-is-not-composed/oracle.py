"""Brute-force oracle, written apart from the gate's arm loops.

It asks a different question: instead of comparing totals, it walks every
prefix of the component list and tracks the margin left on the shared cap
(shared_cap minus what has been spent so far, exact Fractions), and it reads
each local bit as the sign of cap minus cost. It then rebuilds the expected
row from those bits with its own ordering. Costs are never negative (the
gate refuses them), so the margin of the full prefix is the smallest one;
the oracle still checks every prefix rather than relying on that.
"""

from fractions import Fraction


def local_bits(components):
    """1 for a component whose remaining local margin is >= 0, else 0."""
    return [1 if Fraction(c["cap"]) - Fraction(c["cost"]) >= 0 else 0 for c in components]


def prefix_margins(plan):
    margins, left = [], Fraction(plan["shared_cap"])
    for c in plan["components"]:
        left = left - Fraction(c["cost"])
        margins.append(left)
    return margins


def expected_row(plan):
    comps = plan["components"]
    bits = local_bits(comps)
    first_bad = None
    for idx in range(len(bits) - 1, -1, -1):
        if bits[idx] == 0:
            first_bad = comps[idx]["name"]
    shared_ok = all(m >= 0 for m in prefix_margins(plan))
    if first_bad is None:
        row_a = ("PASS", "local_ok")
    else:
        row_a = ("FAIL", "local_overrun:" + first_bad)
    if first_bad is not None:
        row_b = ("FAIL", "local_overrun:" + first_bad)
    elif not shared_ok:
        row_b = ("FAIL", "shared_overrun")
    else:
        row_b = ("PASS", "composed_ok")
    return row_a + row_b
