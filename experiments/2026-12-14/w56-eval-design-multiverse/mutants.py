"""Mutant suite: each mutant edits one anchor in a copy of proto.py and runs the unit tests; killed = an assertion fails."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.path.basename(HERE)

MUTANTS = [
    # five executed in the research note
    ("m01_threshold_gt", "if v >= t:", "if v > t:"),
    ("m02_sample_order_ignored", 'if order == "desc":\n        xs = xs[::-1]\n    elif order == "odd_first":\n        xs = xs[1::2] + xs[0::2]', "if False:\n        xs = xs[::-1]"),
    ("m03_tiebreak_last_dim", 'fragile, ties = tied[0], ",".join(tied)', 'fragile, ties = tied[-1], ",".join(tied)'),
    ("m04_interaction_reason_dropped", '    elif sweep_flips == 0 and rate > m["hmax"]:\n        v = ("ESCALATE", "interaction_only")\n', ""),
    ("m05_band_ge", 'return "A" if d > m["band"] else "B" if d < -m["band"] else "TIE"', 'return "A" if d >= m["band"] else "B" if d <= -m["band"] else "TIE"'),
    # twenty spec mutants
    ("s01_unmeasured_in_denominator", "rate = chk(F(flips, measured))", "rate = chk(F(flips, measured + unmeasured))"),
    ("s02_baseline_as_alternative", "others = [ix for ix in idx_grid if ix != base_idx]", "others = list(idx_grid)"),
    ("s03_ratio_zero_is_tie", 'if hi == 0:\n            return "UNMEASURED"', 'if hi == 0:\n            return "TIE"'),
    ("s04_bucket_div_100", "// 101, k - 1", "// 100, k - 1"),
    ("s05_swap_arms", '(ra, ma), (rb, mb) = stats["a"], stats["b"]', '(ra, ma), (rb, mb) = stats["b"], stats["a"]'),
    ("s06_odd_first_from_0", "xs = xs[1::2] + xs[0::2]", "xs = xs[0::2] + xs[1::2]"),
    ("s07_bool_as_int", '"int": type(x) is int', '"int": isinstance(x, int)'),
    ("s08_int_as_string", '"str": type(x) is str', '"str": type(x) in (str, int)'),
    ("s09_bare_int", 'if not INT_RE.fullmatch(s):\n        raise Deny("bad_number")\n    return int(s)', "return int(s)"),
    ("s10_bom_after_decode", 'if data.startswith(b"\\xef\\xbb\\xbf"):\n        raise Deny("bom_rejected")\n    try:\n        return data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError:\n        raise Deny("bad_utf8")',
     'try:\n        text = data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError:\n        raise Deny("bad_utf8")\n    if text.startswith("\\ufeff"):\n        raise Deny("bom_rejected")\n    return text'),
    ("s11_no_pairs_hook", "object_pairs_hook=_pairs, ", ""),
    ("s12_no_parse_constant", "parse_constant=_const, ", ""),
    ("s13_no_parse_int", "parse_int=_int, ", ""),
    ("s14_depth_counts_strings", "        if ins:\n            if esc:", "        if False:\n            if esc:"),
    ("s15_no_grid_cap", "if cells > MAX_CELLS:", "if False:"),
    ("s16_no_bit_check", "if b > BIT_BUDGET:", "if False:"),
    ("s17_path_stat", "st = os.fstat(fd)", "st = os.stat(path)"),
    ("s18_no_nofollow", "os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NONBLOCK"),
    ("s19_hold_exits_0", 'return 0 if v == "HEALTHY" else 1', 'return 0 if v in ("HEALTHY", "HOLD") else 1'),
    ("s20_float_reaches_verdict", "def _float(s):\n    return FloatTok()", "def _float(s):\n    return int(float(s))"),
    # oracle-only survivors of the research probe
    ("o01_ratio_floor_strict", 'if chk(min(ra, rb) / hi) >= m["rf"]:', 'if chk(min(ra, rb) / hi) > m["rf"]:'),
    ("o02_escalate_strict", 'elif rate >= m["emin"]:', 'elif rate > m["emin"]:'),
    ("o03_healthy_strict", 'elif rate <= m["hmax"]:', 'elif rate < m["hmax"]:'),
    ("o04_sample_last_n", "ordered(m, arm, order)[:n]", "ordered(m, arm, order)[-n:]"),
    ("o05_unmeasured_as_flip", 'return c != "UNMEASURED" and c != base', "return c != base"),
    ("o06_json_item_order", 'xs = sorted((it for it in m["items"] if it["arm"] == arm), key=lambda it: it["id"])', 'xs = [it for it in m["items"] if it["arm"] == arm]'),
    # W56 additions
    ("x01_stderr_echo_on", '    for k in o:  # unknown keys first, in input order\n        if k not in keys:\n            raise Deny("unknown_key")',
     '    for k in o:  # unknown keys first, in input order\n        if k not in keys:\n            DETAIL["unknown_key"] = "key " + k\n            raise Deny("unknown_key")'),
    ("x02_top_non_object_bad_type", 'if type(doc) is not dict:  # D6: a top-level non-object is bad_schema\n        raise Deny("bad_schema")', 'if type(doc) is not dict:\n        raise Deny("bad_type")'),
    ("x03_nul_path_uncaught", '    except ValueError:\n        raise Deny("io_error")\n    try:', "    try:"),
    ("x04_pair_rate_0_for_t0", "rates = {d: (chk(F(f, t)) if t else None)", "rates = {d: (chk(F(f, t)) if t else F(0))"),
    ("x05_reversals_count_tie", 'return base in ("A", "B") and c in ("A", "B") and c != base', 'return base in ("A", "B") and c != "UNMEASURED" and c != base'),
]
EQUIVALENT = [
    ("e01_float_cast_gate", 'elif rate >= m["emin"]:', 'elif float(rate) >= float(m["emin"]):'),
    ("e02_noop_floor_div", "tot = chk(tot + v)", "tot = chk((tot + v) // 1 + (tot + v) % 1)"),
    ("e03_skip_bit_check_gap", 'd = chk(ra - rb) if rule == "rate_gap" else chk(ma - mb)', 'd = (ra - rb) if rule == "rate_gap" else (ma - mb)'),
    ("e04_noop_slice", "xs = xs[::-1]\n", "xs = xs[::-1][:]\n"),
]
CONTROL = ("control_unmutated", "", "")
ABSENT = ("probe_absent_anchor", "ANCHOR_THAT_DOES_NOT_EXIST", "x")


def run_one(m):
    name, anchor, repl = m
    with open(os.path.join(HERE, "proto.py")) as fh:
        src = fh.read()
    if anchor and src.count(anchor) != 1:
        return name, "RUNNER_ERROR"
    with tempfile.TemporaryDirectory() as td:
        dst = os.path.join(td, NAME)
        shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(os.path.join(HERE, "..", "README.md"), os.path.join(td, "README.md"))
        with open(os.path.join(dst, "proto.py"), "w") as fh:
            fh.write(src.replace(anchor, repl) if anchor else src)
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"], cwd=dst, capture_output=True, text=True,
                           timeout=900, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", W56_MUTANT_RUN="1"))
    tail = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""
    if r.returncode == 0:
        return name, "SURVIVED"
    return name, "KILLED" if "failures=" in tail else "ERRORED"


def main():
    allm = MUTANTS + EQUIVALENT + [CONTROL, ABSENT]
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = dict(ex.map(run_one, allm))
    for name, _, _ in MUTANTS:
        print("%-34s %s" % (name, res[name]))
    for name, _, _ in EQUIVALENT:
        print("%-34s %s (equivalent; not counted)" % (name, res[name]))
    print("%-34s %s" % (CONTROL[0], res[CONTROL[0]]))
    print("%-34s %s" % (ABSENT[0], res[ABSENT[0]]))
    killed = sum(res[n] == "KILLED" for n, _, _ in MUTANTS)
    ok = killed == len(MUTANTS) and res[CONTROL[0]] == "SURVIVED" and res[ABSENT[0]] == "RUNNER_ERROR"
    print("mutants killed %d/%d; control %s; absent anchor %s" % (killed, len(MUTANTS), res[CONTROL[0]], res[ABSENT[0]]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
