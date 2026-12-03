"""Independent oracle for arm B, written apart from precision_gate.

It shares no function with the gate: numbers are parsed by hand into an
integer and a power of ten, arithmetic is exact `fractions.Fraction`, and
the value check enumerates the candidate decimal strings at the reported
place and finds the one the declared half-up rule picks (ties away from
zero). Inputs are assumed to have passed the gate's loader already.
"""

from fractions import Fraction


def split_number(text):
    """-> (negative, integer part, fraction part, exponent, has exponent)."""
    neg = text.startswith("-")
    body = text[1:] if neg else text
    exp, has_exp = 0, False
    for mark in ("e", "E"):
        if mark in body:
            body, tail = body.split(mark)
            exp, has_exp = int(tail), True
    whole, _, frac = body.partition(".")
    return neg, whole, frac, exp, has_exp


def value_of(text):
    neg, whole, frac, exp, _ = split_number(text)
    mag = Fraction(int(whole + frac)) * Fraction(10) ** (exp - len(frac))
    return -mag if neg else mag


def place_of(text):
    _, _, frac, exp, _ = split_number(text)
    return exp - len(frac)


def sf_of(text):
    _, whole, frac, _, _ = split_number(text)
    joined = whole + frac
    i = 0
    while i < len(joined) and joined[i] == "0":
        i += 1
    return len(joined) - i


def unreadable(text):
    _, whole, frac, _, has_exp = split_number(text)
    if frac or "." in text or has_exp:
        return False
    return int(whole) % 10 == 0


def exact(op, a, b):
    x, y = value_of(a), value_of(b)
    return {"mul": x * y, "div": x / y, "add": x + y, "sub": x - y}[op]


def nearest_at(value, place):
    """Candidates n*10**place around value; the one half-up (away from zero) picks."""
    unit = Fraction(10) ** place
    scaled = abs(value) / unit
    low = scaled.numerator // scaled.denominator
    best = None
    for n in (low - 1, low, low + 1, low + 2):
        if n < 0:
            continue
        gap = abs(Fraction(n) - scaled)
        if gap < Fraction(1, 2) or (gap == Fraction(1, 2) and n > scaled):
            best = n
    signed = -best if value < 0 else best
    return Fraction(signed) * unit


def arm_b(case):
    op, a, b, rep = case["op"], case["a"], case["b"], case["reported"]
    true = exact(op, a, b)
    if nearest_at(true, place_of(rep)) != value_of(rep):
        return "FAIL", "wrong_value"
    inputs = [t for t, ex in ((a, case.get("a_exact", False)), (b, case.get("b_exact", False))) if not ex]
    if unreadable(rep) or any(unreadable(t) for t in inputs):
        return "ESCALATE", "ambiguous_trailing_zeros"
    if not inputs:
        return "PASS", "justified"
    if op in ("mul", "div"):
        over = sf_of(rep) > min(sf_of(t) for t in inputs)
    else:
        over = -place_of(rep) > min(-place_of(t) for t in inputs)
    return ("FAIL", "false_precision") if over else ("PASS", "justified")


GRID_INPUTS = ("1.2", "0.30", "45", "9.96", "2.5", "100.0", "0.007", "40", "1.5e2", "-3.1")
GRID_PLACES = (-3, -2, -1, 0, 1, 2)


def plain(n, place):
    """The decimal string for the integer n times 10**place, as written digits."""
    sign = "-" if n < 0 else ""
    digits = str(abs(n))
    if place >= 0:
        return sign + digits + "0" * place
    digits = digits.rjust(-place + 1, "0")
    return sign + digits[:place] + "." + digits[place:]


def scientific(n, place):
    sign = "-" if n < 0 else ""
    digits = str(abs(n))
    head = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
    return "%s%se%d" % (sign, head, place + len(digits) - 1)


def grid():
    """Every pair of grid inputs, each op, each exact flag pair, and reported
    strings at each grid place: the two integers either side of the exact
    value and one more each way, in plain form and (above the units place)
    in exponent form. Zero values and a zero difference are left out."""
    out = []
    for a in GRID_INPUTS:
        for b in GRID_INPUTS:
            for op in ("mul", "div", "add", "sub"):
                true = exact(op, a, b)
                if true == 0:
                    continue
                for a_exact in (False, True):
                    for b_exact in (False, True):
                        seen = set()
                        for place in GRID_PLACES:
                            scaled = true / Fraction(10) ** place
                            low = scaled.numerator // scaled.denominator
                            for n in (low - 1, low, low + 1, low + 2):
                                if n == 0:
                                    continue
                                forms = [plain(n, place)] + ([scientific(n, place)] if place > 0 else [])
                                for rep in forms:
                                    if rep in seen:
                                        continue
                                    seen.add(rep)
                                    out.append({"id": "g%d" % len(out), "op": op, "a": a, "b": b,
                                                "reported": rep, "a_exact": a_exact, "b_exact": b_exact})
    return out


if __name__ == "__main__":
    import sys
    import precision_gate
    cases = grid()
    agree = sum(1 for c in cases if precision_gate.arm_b(precision_gate.check_case(c, c["id"])) == arm_b(c))
    sys.stdout.write("grid %d cases, oracle agrees with arm B on %d\n" % (len(cases), agree))
    sys.exit(0 if agree == len(cases) else 1)
