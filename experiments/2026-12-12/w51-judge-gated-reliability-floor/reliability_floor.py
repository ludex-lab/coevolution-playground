#!/usr/bin/env python3
"""w51 judge-gated reliability floor: a clean-room toy gate (Python stdlib only).

Usage: python3 -B reliability_floor.py case.json
Exit: 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY (empty stdout, one stderr line).
All verdict decisions use exact Fractions; float sqrt is used only to print.
"""
import json
import math
import sys
from fractions import Fraction

CAP = 65536
MAX_INT_DIGITS = 30
MAX_PAIRS = 4000
K_MAX = 16
Z2 = Fraction("3.8416")  # z = 1.96, two-sided 95%
TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}  # declared, not enforced (W49/W50 convention)
TOP_KEYS = ("K", "calibration", "estimand", "gated", "gold_design", "j_floor",
            "min_per_class", "on_expiry", "on_unmeasured", "slip_tolerance")
GATED_KEYS = ("accepted", "n")
CAL_KEYS = ("K_cal", "attested_random_or_stratified_from_gated", "calibrated_on",
            "gold_source", "judge_id", "pairs")
DESIGNS = ("random_subsample", "class_stratified")
SEV_RANK = {"ESCALATE": 0, "HOLD": 1}


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


class ExpNumber(object):
    """A JSON number written in exponent form; never turned into a value."""
    def __init__(self, text):
        self.text = text


def esc(text, limit=80):
    out = []
    for ch in text[:limit]:
        if ch == "\\":
            out.append("\\\\")
        elif ch.isprintable():
            out.append(ch)
        else:
            o = ord(ch)
            if o < 0x100:
                out.append("\\x%02x" % o)
            elif o < 0x10000:
                out.append("\\u%04x" % o)
            else:
                out.append("\\U%08x" % o)
    if len(text) > limit:
        out.append("...")
    return "".join(out)


def _parse_int(text):
    if len(text.lstrip("-")) > MAX_INT_DIGITS:
        raise Deny("bad_json", "integer longer than %d digits" % MAX_INT_DIGITS)
    return int(text)


def _parse_float(text):
    if "e" in text or "E" in text:
        return ExpNumber(text)
    return Fraction(text)


def _parse_constant(text):
    raise Deny("bad_json", "non-finite number %s" % esc(text))


def _pairs_hook(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise Deny("bad_json", "duplicate key %s" % esc(k))
        obj[k] = v
    return obj


def load(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read(CAP + 1)
    except (OSError, ValueError):
        raise Deny("missing_file", "cannot read %s" % esc(path))
    if len(data) > CAP:
        raise Deny("oversized", "file exceeds %d bytes" % CAP)
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_json", "UTF-8 byte order mark")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "not UTF-8")
    try:
        return json.loads(text, parse_float=_parse_float, parse_int=_parse_int,
                          parse_constant=_parse_constant, object_pairs_hook=_pairs_hook)
    except Deny:
        raise
    except (RecursionError, OverflowError, MemoryError):
        raise Deny("bad_json", "nesting or size too deep to parse")
    except json.JSONDecodeError as e:
        raise Deny("bad_json", "%s at line %d column %d" % (esc(e.msg), e.lineno, e.colno))
    except (ValueError, TypeError) as e:
        raise Deny("bad_json", esc(type(e).__name__))


def is_int(v):
    return type(v) is int


def need_int(v, where):
    if not is_int(v):
        raise Deny("bad_type", "%s must be an integer" % where)
    return v


def need_num(v, where):
    if isinstance(v, ExpNumber):
        raise Deny("bad_threshold", "%s uses exponent form %s" % (where, esc(v.text)))
    if is_int(v):
        return Fraction(v)
    if type(v) is Fraction:
        return v
    raise Deny("bad_type", "%s must be a decimal number" % where)


def need_text(v, where):
    if type(v) is not str or not v or len(v) > 120:
        raise Deny("bad_type", "%s must be a non-empty string of at most 120 characters" % where)
    return v


def check_keys(obj, keys, where):
    extra = sorted(k for k in obj if k not in keys)
    if extra:
        raise Deny("unknown_key", "%s has unknown key %s" % (where, esc(extra[0])))
    missing = sorted(k for k in keys if k not in obj)
    if missing:
        raise Deny("missing_field", "%s is missing %s" % (where, missing[0]))


def check_date(v):
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        raise Deny("bad_type", "calibration.calibrated_on must be a YYYY-MM-DD date")
    y, m, d = v[0:4], v[5:7], v[8:10]
    if not (y.isdigit() and m.isdigit() and d.isdigit() and y.isascii() and m.isascii() and d.isascii()):
        raise Deny("bad_type", "calibration.calibrated_on must be a YYYY-MM-DD date")
    mdays = [31, 29 if (int(y) % 4 == 0 and (int(y) % 100 != 0 or int(y) % 400 == 0)) else 28,
             31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if not (1 <= int(m) <= 12 and 1 <= int(d) <= mdays[int(m) - 1]):
        raise Deny("bad_type", "calibration.calibrated_on is not a calendar date")
    return v


def validate(obj):
    if type(obj) is not dict:
        raise Deny("not_object", "top level must be a JSON object")
    check_keys(obj, TOP_KEYS, "case")
    c = {}
    if obj["estimand"] != "item_fixed" or type(obj["estimand"]) is not str:
        raise Deny("bad_estimand", "estimand must be item_fixed")
    c["K"] = need_int(obj["K"], "K")
    if not 1 <= c["K"] <= K_MAX:
        raise Deny("bad_K", "K must be in 1..%d" % K_MAX)
    g = obj["gated"]
    if type(g) is not dict:
        raise Deny("bad_type", "gated must be an object")
    check_keys(g, GATED_KEYS, "gated")
    c["accepted"] = need_int(g["accepted"], "gated.accepted")
    c["n"] = need_int(g["n"], "gated.n")
    if c["n"] < 1:
        raise Deny("bad_count", "gated.n must be at least 1")
    if not 0 <= c["accepted"] <= c["n"]:
        raise Deny("bad_count", "gated.accepted must be in 0..gated.n")
    if type(obj["gold_design"]) is not str or obj["gold_design"] not in DESIGNS:
        raise Deny("bad_gold_design", "gold_design must be random_subsample or class_stratified")
    c["design"] = obj["gold_design"]
    cal = obj["calibration"]
    if type(cal) is not dict:
        raise Deny("bad_type", "calibration must be an object")
    check_keys(cal, CAL_KEYS, "calibration")
    c["K_cal"] = need_int(cal["K_cal"], "calibration.K_cal")
    if not 1 <= c["K_cal"] <= K_MAX:
        raise Deny("bad_K", "calibration.K_cal must be in 1..%d" % K_MAX)
    c["judge_id"] = need_text(cal["judge_id"], "calibration.judge_id")
    c["gold_source"] = need_text(cal["gold_source"], "calibration.gold_source")
    c["calibrated_on"] = check_date(cal["calibrated_on"])
    if type(cal["attested_random_or_stratified_from_gated"]) is not bool:
        raise Deny("bad_attestation", "attested_random_or_stratified_from_gated must be true or false")
    c["attested"] = cal["attested_random_or_stratified_from_gated"]
    pairs = cal["pairs"]
    if type(pairs) is not list:
        raise Deny("bad_type", "calibration.pairs must be a list")
    if not 1 <= len(pairs) <= MAX_PAIRS:
        raise Deny("bad_count", "calibration.pairs must hold 1..%d pairs" % MAX_PAIRS)
    for i, p in enumerate(pairs):
        if type(p) is not list or len(p) != 2 or not all(is_int(v) and v in (0, 1) for v in p):
            raise Deny("bad_label", "pairs[%d] must be [gate, gold] with each 0 or 1" % i)
    if len(pairs) > c["n"]:
        raise Deny("bad_count", "more gold pairs than gated items")
    c["pairs"] = pairs
    c["j_floor"] = need_num(obj["j_floor"], "j_floor")
    if not 0 < c["j_floor"] <= 1:
        raise Deny("bad_threshold", "j_floor must be in (0, 1]")
    c["min_per_class"] = need_int(obj["min_per_class"], "min_per_class")
    if not 1 <= c["min_per_class"] <= MAX_PAIRS:
        raise Deny("bad_threshold", "min_per_class must be in 1..%d" % MAX_PAIRS)
    c["tol"] = need_num(obj["slip_tolerance"], "slip_tolerance")
    if not 0 <= c["tol"] < 1:
        raise Deny("bad_threshold", "slip_tolerance must be in [0, 1)")
    if type(obj["on_expiry"]) is not str or obj["on_expiry"] not in ("HOLD", "DENY"):
        raise Deny("bad_on_expiry", "on_expiry must be HOLD or DENY")
    c["on_expiry"] = obj["on_expiry"]
    if type(obj["on_unmeasured"]) is not str or obj["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured", "on_unmeasured must be HOLD")
    c["on_unmeasured"] = obj["on_unmeasured"]
    return c


def ac_var(x, n):
    """Agresti-Coull adjusted variance p~(1-p~)/(n+z^2), exact."""
    nt = n + Z2
    pt = (x + Z2 / 2) / nt
    return pt * (1 - pt) / nt


def ge_root(a, s2):
    """a >= sqrt(s2), exact (s2 >= 0)."""
    return a >= 0 and a * a >= s2


def gt_root(a, s2):
    """a > sqrt(s2), exact (s2 >= 0)."""
    return a > 0 and a * a > s2


def fmt(x):
    q = round(Fraction(x) * 1000000)
    sign = "-" if q < 0 else ""
    q = abs(q)
    return "%s%d.%06d" % (sign, q // 1000000, q % 1000000)


def fmt_s(x):
    q = round(Fraction(x) * 1000000)
    if q == 0:
        return "0.000000"
    return ("+" if q > 0 else "") + fmt(x)


def root(v):
    return Fraction(math.sqrt(float(v)))


def clip01(x):
    return min(max(x, Fraction(0)), Fraction(1))


def evaluate(c):
    """Return (findings, lines). findings: list of (severity, code, detail)."""
    F = []
    L = []
    N, A = c["n"], c["accepted"]
    r = Fraction(A, N)
    pairs = c["pairs"]
    n1 = sum(1 for f, y in pairs if y == 1)
    n0 = len(pairs) - n1
    x1 = sum(1 for f, y in pairs if y == 1 and f == 1)
    x0 = sum(1 for f, y in pairs if y == 0 and f == 1)
    ng = n1 + n0
    floor, tol, mpc = c["j_floor"], c["tol"], c["min_per_class"]
    L.append("case estimand=item_fixed K=%d K_cal=%d gold_design=%s attested=%s on_expiry=%s on_unmeasured=%s"
             % (c["K"], c["K_cal"], c["design"], "true" if c["attested"] else "false", c["on_expiry"], c["on_unmeasured"]))
    L.append("calibration judge_id=%s gold_source=%s calibrated_on=%s"
             % (esc(c["judge_id"]), esc(c["gold_source"]), c["calibrated_on"]))
    L.append("thresholds j_floor=%s exact=%s min_per_class=%d slip_tolerance=%s exact=%s z2=3.8416"
             % (fmt(floor), floor, mpc, fmt(tol), tol))
    L.append("gated accepted=%d n=%d r=%s exact=%s (unit: rate)" % (A, N, fmt(r), r))
    empty = n1 == 0 or n0 == 0
    small = [("n1", n1), ("n0", n0)]
    small = [(k, v) for k, v in small if 0 < v and v < mpc]
    counts_ok = not empty and not small
    L.append("gold n_gold=%d n1=%d n0=%d x1=%d x0=%d classes=%s"
             % (ng, n1, n0, x1, x0, "empty" if empty else ("small" if small else "ok")))
    if empty:
        F.append(("HOLD", "gold_class_empty", "n1=%d n0=%d; an empty class is never read as q=0" % (n1, n0)))
    if small:
        F.append(("HOLD", "gold_too_small", " ".join("%s=%d<min_per_class=%d" % (k, v, mpc) for k, v in small)))
    k_ok = c["K_cal"] == c["K"]
    if not k_ok:
        F.append(("HOLD", "calibration_not_at_gate_K", "K=%d K_cal=%d; calibration is never extrapolated" % (c["K"], c["K_cal"])))
    if not c["attested"]:
        F.append(("HOLD", "calibration_unattested", "gold provenance not attested; on_unmeasured=HOLD"))
    clears = False
    J = q1 = q0 = vJ = None
    if empty:
        L.append("gate n/a (empty gold class)")
        L.append("J n/a (empty gold class)")
    else:
        q1 = Fraction(x1, n1)
        q0 = Fraction(x0, n0)
        J = q1 - q0
        vJ = ac_var(x1, n1) + ac_var(x0, n0)
        L.append("gate q1_hat=%s q0_hat=%s (unit: rate)" % (fmt(q1), fmt(q0)))
        clears = ge_root(J - floor, Z2 * vJ)
        half = Fraction(49, 25) * root(vJ)
        L.append("J J_hat=%s exact=%s ci95=[%s, %s] (Agresti-Coull, unit: rate difference) J_lb_vs_floor=%s"
                 % (fmt_s(J), J, fmt_s(J - half), fmt_s(J + half), "clears" if clears else "below"))
        if J == 0:
            F.append(("HOLD", "uninformative_gate", "J_hat=0 exactly; no division"))
        elif J < 0:
            if gt_root(-J, Z2 * vJ):
                F.append(("ESCALATE", "inverted_gate", "J upper 95%% bound < 0 (J_hat=%s exact=%s)" % (fmt_s(J), J)))
            else:
                F.append(("HOLD", "j_sign_unresolved", "J_hat=%s < 0 but upper 95%% bound >= 0" % fmt_s(J)))
        elif not clears:
            F.append(("HOLD", "below_reliability_floor", "J lower 95%% bound < j_floor=%s (J_hat=%s exact=%s)" % (floor, fmt_s(J), J)))
    random_design = c["design"] == "random_subsample"
    ybar = Fraction(n1, ng)
    v_gold = ac_var(n1, ng)
    if random_design:
        L.append("gold_mean y_bar=%s se=%s (unit: rate)" % (fmt(ybar), fmt(root(v_gold))))
        fbar = Fraction(x1 + x0, ng)
        cov = Fraction(x1, ng) - fbar * ybar
        varf = fbar * (1 - fbar)
        lam = Fraction(0) if varf == 0 else clip01(cov / ((1 + Fraction(ng, N)) * varf))
        theta = ybar + lam * (r - fbar)
        classic = ybar + (r - fbar)
        L.append("ppi_tuned theta=%s raw=%s lambda=%s (our reconstruction, UNVERIFIED against arXiv 2311.01453)"
                 % (fmt(clip01(theta)), fmt_s(theta), fmt(lam)))
        L.append("ppi_classic theta=%s raw=%s (lambda=1, comparison only)" % (fmt(clip01(classic)), fmt_s(classic)))
        if theta < 0 or theta > 1:
            F.append(("HOLD", "clipped_estimate", "ppi_tuned raw=%s exact=%s clipped=%s" % (fmt_s(theta), theta, fmt(clip01(theta)))))
    else:
        L.append("gold_mean n/a (class_stratified gold; never used as a fallback)")
        L.append("ppi_tuned n/a (class_stratified gold)")
        L.append("ppi_classic n/a (class_stratified gold)")
    rg = None
    rg_clipped = False
    v_rg = None
    if counts_ok and k_ok and not empty and clears:
        raw = (r - q0) / J
        pc = clip01(raw)
        v_rg = (ac_var(A, N) + (1 - pc) ** 2 * ac_var(x0, n0) + pc ** 2 * ac_var(x1, n1)) / (J * J)
        if v_rg < v_gold:
            rg = raw
            rg_clipped = raw < 0 or raw > 1
            L.append("rg pi_hat=%s raw=%s exact=%s se_rg=%s se_gold=%s (unit: rate)"
                     % (fmt(pc), fmt_s(raw), raw, fmt(root(v_rg)), fmt(root(v_gold))))
            if rg_clipped:
                F.append(("HOLD", "clipped_estimate", "rg raw=%s exact=%s clipped=%s" % (fmt_s(raw), raw, fmt(pc))))
        else:
            L.append("rg suppressed (se_rg=%s >= se_gold=%s)" % (fmt(root(v_rg)), fmt(root(v_gold))))
            F.append(("HOLD", "rg_not_more_precise", "se_rg=%s >= se_gold=%s" % (fmt(root(v_rg)), fmt(root(v_gold)))))
    else:
        L.append("rg suppressed (needs classes ok, K_cal=K and J lower 95% bound >= j_floor)")
    if rg is None and not random_design:
        F.append(("HOLD", "no_unbiased_fallback", "class_stratified gold and no reported rg"))
    est = v = None
    src = None
    if rg is not None and not rg_clipped:
        est, v, src = rg, v_rg, "rg"
    elif rg is None and random_design:
        est, v, src = ybar, v_gold, "gold_mean"
    if est is None:
        L.append("slip n/a (no unclipped unbiased estimate)")
    else:
        d = r - est
        ad = abs(d)
        if ge_root(tol - ad, Z2 * v):
            res = "within"
        elif gt_root(ad - tol, Z2 * v):
            res = "exceeds"
        else:
            res = "inconclusive"
        L.append("slip source=%s r-pi_hat=%s |r-pi_hat|=%s exact=%s tol-|r-pi_hat| exact=%s point_within_tol=%s ci_test=%s (unit: rate)"
                 % (src, fmt_s(d), fmt(ad), ad, tol - ad, "yes" if ad <= tol else "no", res))
        if res == "exceeds" and src == "gold_mean":
            F.append(("HOLD", "gold_mean_disagrees", "%s by %s vs gold_mean; gold-only evidence, gate not fit to correct (unit: rate)" % ("inflated" if d > 0 else "deflated", fmt_s(d))))
        elif res == "exceeds":
            F.append(("ESCALATE", "reported_rate_biased", "%s by %s vs %s (unit: rate)" % ("inflated" if d > 0 else "deflated", fmt_s(d), src)))
        elif res == "inconclusive":
            F.append(("HOLD", "slip_inconclusive", "|r-pi_hat| vs tol undecided at 95%% (source %s)" % src))
    F.sort(key=lambda f: (SEV_RANK[f[0]], f[1]))
    for sev, code, detail in F:
        L.append("finding %s %s: %s" % (sev, code, detail))
    if F:
        L.append("verdict %s %s" % (F[0][0], F[0][1]))
    else:
        L.append("verdict HEALTHY")
    return F, L


def run_obj(obj):
    """Validate a parsed object and evaluate. Returns (exit, stdout, stderr)."""
    try:
        c = validate(obj)
    except Deny as d:
        return 2, "", "DENY %s: %s\n" % (d.code, d.detail)
    F, L = evaluate(c)
    return (1 if F else 0), "\n".join(L) + "\n", ""


def main(argv):
    if len(argv) != 2:
        return 2, "", "DENY missing_file: usage reliability_floor.py case.json\n"
    try:
        obj = load(argv[1])
    except Deny as d:
        return 2, "", "DENY %s: %s\n" % (d.code, d.detail)
    return run_obj(obj)


if __name__ == "__main__":
    code, out, err = main(sys.argv)
    sys.stdout.buffer.write(out.encode("utf-8"))
    sys.stderr.buffer.write(err.encode("utf-8"))
    sys.exit(code)
