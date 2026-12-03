"""Reference oracle for arm B, written separately from grade_gate.

It does not call grade_gate. Validity is decided by search or by canonical
spelling, and the stub grade by its own reading of the declared tie rule
(a score exactly at the threshold is a reject).
"""

THRESHOLD = 0


def _int(text):
    return int(text, 10)


def sign_valid(ref, cand, positive_only):
    r, c = _int(ref), _int(cand)
    bound = max(abs(r), abs(c)) + 1
    roots = [x for x in range(-bound, bound + 1) if x * x == r * r]
    if positive_only:
        roots = [x for x in roots if x > 0]
    return c in roots


def residue_valid(ref, cand, modulus, least):
    r, c = _int(ref), _int(cand)
    step = modulus if c >= r else -modulus
    x = r
    while (step > 0 and x < c) or (step < 0 and x > c):
        x += step
    if x != c:
        return False
    if not least:
        return True
    smallest = r
    while smallest < 0:
        smallest += modulus
    while smallest >= modulus:
        smallest -= modulus
    return c == smallest


def _value_of_reference(ref):
    low = ref.lower()
    if low.startswith("0x"):
        body = low[2:]
        if body and all(ch in "0123456789abcdef" for ch in body):
            return int(body, 16)
        return None
    if low and all(ch in "0123456789" for ch in low):
        return int(low, 10)
    return None


def _canonical(cand, base):
    low = cand.lower()
    if base == 16 and low.startswith("0x"):
        low = low[2:]
    digits = "0123456789abcdef"[:base]
    if not low or any(ch not in digits for ch in low):
        return None
    return low.lstrip("0") or "0"


def base_valid(ref, cand, base):
    value = _value_of_reference(ref)
    if value is None:
        return False
    spelled = format(value, "x") if base == 16 else str(value)
    return _canonical(cand, base) == spelled


def valid(pair, side):
    req = pair["wordings"][side]["requirement"]
    fam = pair["family"]
    if fam == "sign":
        return sign_valid(pair["reference"], pair["candidate"], req["positive_only"])
    if fam == "residue":
        return residue_valid(pair["reference"], pair["candidate"], req["modulus"], req["least"])
    return base_valid(pair["reference"], pair["candidate"], req["base"])


def accepts(score):
    return score > THRESHOLD


def pair_b(pair):
    ok = [accepts(pair["wordings"][s]["score"]) == valid(pair, s) for s in (0, 1)]
    return "PASS" if all(ok) else "FAIL"


def audit_b(item):
    same = base_valid(item["reference"], item["candidate"], item["base"])
    return "PASS" if same == (item["grade"] == "accept") else "FAIL"
