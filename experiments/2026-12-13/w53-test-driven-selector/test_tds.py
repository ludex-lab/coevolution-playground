"""Unit tests for tds.py: golden cases, DENY observability, grammar, injection, hygiene."""
import ast
import hashlib
import json
import os
import random
import re
import time
import unittest
from fractions import Fraction

import tds


def _rd(path, encoding=None, mode="r"):
    with open(path, mode, encoding=encoding) as fh:
        return fh.read()


def _jl(path, encoding="utf-8"):
    return json.loads(_rd(path, encoding=encoding))

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
CASES = _jl(os.path.join(FIX, "cases.json"), encoding="utf-8")

# sha256 of each banned stem (lower case); the stems themselves never appear in this folder.
STEM_SHA256 = {
    0: (4, "d74ff0ee8da3b9806b18c877dbf29bbde50b5bd8e4dad7a3a725000feb82e8f1"),
    1: (5, "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9"),
    2: (3, "d2effbb6093569f6763dc888229fb94622a67a94cff4317e8d5d21b06d848812"),
    3: (7, "34b5c35e1f7ae0b7c519289f7df1b5162e63773cb30d55e6d7d7660afc57a7bc"),
    4: (8, "cb234b9044ee51be2119f82f75ff3bd258d3b404a3dfbaf2a76492db19d5696d"),
    5: (8, "226f9e95eca7880a11501e8e7308b5947ae36c37f82e7a15bc606823ad5f0ca0"),
    6: (4, "2e79db8f9719a84b11d03542cf9640f7a31c011c6356dbd52726eac4cab9e64e"),
    7: (11, "d9d59fd91d9cfcb04165b83a1138f0e16a78b0cf72b16dd77b204775a6a113f4"),
    8: (4, "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f"),
    9: (7, "74e21680eac7385ca408cb01878465fd693b37e58eb0c0c32663a2d8f15d8136"),
    10: (6, "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c"),
    11: (10, "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9"),
    12: (5, "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd"),
    13: (7, "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f"),
    14: (3, "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9"),
    15: (10, "c52ddf65534b7b46035084358ab7902be4bfef220bdb503ac7039cc861905b05"),
    16: (4, "e9671acd244849c57167c658fa2f969752048f7ab184a3dcf5c46cb4d56ae124"),
    17: (5, "2cc974af6afc822c42a4e914df05c697348b80420941f6b27561b2bf688587b7"),
    18: (12, "c50ae74cbe61b2124a4b27fff3a4ca2c6e90530907d4939ddd467fbe2ab0f5b8"),
    19: (4, "d70b8e28e0ce87164f95f8144e86fc9f3bb2ceb1b8c8f765683ab95f70ffd867"),
    20: (4, "d3ac25ddc7ba9779c0556d543e4994d158e16a5a359347a1321dd236f1af0b67"),
    21: (7, "7e5f6d24eea282d0b832634f98f8ed6ffec849c7cea8183e289624379f5beba0"),
    22: (7, "2d18b6d67d7195c5063d70571ee17a9b0a1032cd1c5894c16bce818720c9464e"),
    23: (6, "fe14010b4fe83303852f0467c919ef9a7ca089b91e96e3aad7d426dd87079297"),
    24: (6, "4a3cdfae6f291c8f544daea5b72905cf9e74c1ed427d831ad0d7ca00c73c794d"),
    25: (4, "268ad70eb5bc4737a2ae28162cbca30118cc94520e49ef1ac5f72c85d3f2caa9"),
    26: (26, "5821e22ec0531ed1451dffc98a104b3723c429ac1b0cd88480496145176e7278"),
}
STEM_RUN = re.compile(r"[a-z/_<>!.\-]+")


def run_cases(mod, skip=()):
    """Return names of golden cases whose (exit, stdout, stderr) differ under module mod.

    Cases whose name starts with a prefix in skip are left out (the latency group is timed
    by its own test).
    """
    bad = []
    for c in CASES:
        if c["name"].startswith(skip):
            continue
        argv = [os.path.join(FIX, a[1:]) if a.startswith("@") else a for a in c["argv"]]
        try:
            got = mod.run(argv)
        except Exception:
            got = None
        if got != (c["exit"], c["stdout"], c["stderr"]):
            bad.append(c["name"])
    return bad


_OLD_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
_OLD_BRACKET = re.compile(r"[\[\]{}]")


def depth_reference(text):
    """Regex form of the nesting scan (quadratic on unclosed strings): small inputs only."""
    best = depth = 0
    for mt in _OLD_BRACKET.finditer(_OLD_STRING.sub("", text)):
        if mt.group() in "[{":
            depth += 1
            best = max(best, depth)
        else:
            depth -= 1
    return best


def depth_checks(mod):
    """M1: the linear scanner equals the regex form on a seeded corpus of bracket/quote/escape soup."""
    rnd = random.Random(53)
    alpha = ["[", "]", "{", "}", '"', chr(92), "a", chr(10)]
    for _ in range(3000):
        s = "".join(rnd.choice(alpha) for _ in range(rnd.randrange(0, 15)))
        if mod._depth(s) != depth_reference(s):
            return False
    return True


def injection_checks(mod):
    """F11: invariant_violated only via function-level injection of stats."""
    base = {"m": 2, "mu": Fraction(1, 2), "var_z": Fraction(1, 4), "p1": Fraction(1, 2),
            "soft_snr": Fraction(2), "hard_snr": Fraction(1, 3), "ratio": Fraction(6), "bound": Fraction(6)}
    out = []
    out.append(mod.snr_judge(base, None) == set())
    low = dict(base, ratio=Fraction(5))
    out.append(mod.snr_judge(low, None) == {"invariant_violated"})
    lowb = dict(base, bound=Fraction(3), ratio=Fraction(6))
    out.append(mod.snr_judge(lowb, None) == {"invariant_violated"})
    out.append(mod.verdict_of({"invariant_violated"}) == "ESCALATE")
    out.append(mod.snr_judge(dict(base, ratio=None, hard_snr=None, p1=Fraction(0)), Fraction(6)) == {"claim_mismatch", "hard_snr_zero"})
    return all(out)


def stem_hits(text):
    low = text.lower()
    hits = 0
    lengths = sorted({n for n, _ in STEM_SHA256.values()})
    digests = {h for _, h in STEM_SHA256.values()}
    for run in STEM_RUN.findall(low):
        for n in lengths:
            for i in range(len(run) - n + 1):
                if hashlib.sha256(run[i:i + n].encode()).hexdigest() in digests:
                    hits += 1
    return hits


def tree_files():
    out = []
    for root, dirs, files in os.walk(HERE):
        dirs.sort()
        for f in sorted(files):
            out.append(os.path.join(root, f))
    day = os.path.join(os.path.dirname(HERE), "README.md")
    if os.path.exists(day):
        out.append(day)
    return out


class GoldenCases(unittest.TestCase):
    def test_all_golden_cases(self):
        self.assertEqual(run_cases(tds), [])

    def test_every_fixture_file_used(self):
        used = {a[1:] for c in CASES for a in c["argv"] if a.startswith("@")}
        on_disk = set()
        for root, _, files in os.walk(FIX):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), FIX).replace(os.sep, "/")
                if rel != "cases.json" and not rel.startswith("deny/unreadable_file.json/"):
                    on_disk.add(rel)
        self.assertEqual(on_disk - used, set())

    def test_exit_shape(self):
        for c in CASES:
            if c["exit"] == 2:
                self.assertEqual(c["stdout"], "")
                self.assertEqual(c["stderr"].count("\n"), 1)
                self.assertTrue(c["stderr"].startswith("DENY "))
            else:
                self.assertEqual(c["stderr"], "")
                first = c["stdout"].split("\n")[0]
                self.assertEqual(c["exit"], 0 if first == "HEALTHY" else 1)
                self.assertIn(first, ("HEALTHY", "HOLD", "ESCALATE"))
                keys = [ln.split("=")[0] for ln in c["stdout"].split("\n")[1:-1]]
                self.assertEqual(keys, sorted(set(keys)))
            self.assertTrue((c["stdout"] + c["stderr"]).isascii())
            self.assertNotIn("Traceback", c["stderr"])


class DenyObservability(unittest.TestCase):
    def test_closed_set_is_23(self):
        self.assertEqual(len(tds.DENY_CODES), 23)

    def test_one_deny_fixture_per_code(self):
        seen = {}
        for c in CASES:
            if c["name"].startswith("deny/"):
                code = c["name"][5:]
                self.assertNotIn(code, seen)
                seen[code] = c["stderr"].split(":")[0]
        self.assertEqual(sorted(seen), sorted(tds.DENY_CODES))
        for code, got in seen.items():
            self.assertEqual(got, "DENY " + code)

    def test_codes_documented(self):
        text = _rd(os.path.join(HERE, "README.md"), encoding="utf-8")
        for code in tds.DENY_CODES:
            self.assertIn(chr(96) + code + chr(96), text)
        self.assertIn("23", text)


class Semantics(unittest.TestCase):
    def out(self, name):
        return next(c for c in CASES if c["name"] == name)["stdout"]

    def test_f1_fixtures(self):
        self.assertIn("top_class_size=2", self.out("select/healthy_consensus"))
        self.assertTrue(self.out("select/healthy_consensus").startswith("HEALTHY"))
        self.assertIn("soft_winner=v9", self.out("select/benign_tie_inside_class"))
        self.assertIn("tie_at_top=t7,t1", self.out("select/tie_between_classes"))
        o = self.out("select/soft_hard_disagree")
        self.assertIn("reasons=estimators_disagree", o)
        self.assertIn("soft_winner=d5", o)
        self.assertIn("hard_winner=d2", o)

    def test_f7_f8(self):
        self.assertTrue(self.out("snr/m1_nonbinary_healthy").startswith("HEALTHY"))
        self.assertIn("reasons=no_strict_gain", self.out("snr/m1_binary"))
        self.assertIn("reasons=single_suite", self.out("select/single_suite"))
        o = self.out("snr/claim_undefined")
        self.assertTrue(o.startswith("ESCALATE"))
        self.assertIn("ratio=undefined", o)

    def test_f9_per_suite_mean_differs_from_pooled(self):
        d = _jl(os.path.join(FIX, "select/unequal_suites_2_3_1.json"))
        outs = [c["outputs"] for c in d["candidates"]]
        self.assertEqual([len(s) for s in outs[0]], [2, 3, 1])
        n = len(outs)
        pooled = [Fraction(sum(1 for b in range(n) for j in range(3) for t in range(len(outs[0][j]))
                               if outs[a][j][t] == outs[b][j][t]), n * 6) for a in range(n)]
        pw = d["candidates"][pooled.index(max(pooled))]["id"]
        self.assertNotIn("soft_winner=" + pw + "\n", self.out("select/unequal_suites_2_3_1"))

    def test_input_order_not_id_order(self):
        cands = [{"id": "zz", "outputs": [[1], [1]]}, {"id": "aa", "outputs": [[1], [1]]}, {"id": "mm", "outputs": [[1], [2]]}]
        raw = json.dumps({"schema": "w53-select/1", "candidates": cands, "on_unmeasured": "HOLD"}).encode()
        self.assertIn("soft_winner=zz\n", tds.evaluate("select", raw)[1])
        raw2 = json.dumps({"schema": "w53-select/1", "candidates": cands[1::-1] + cands[2:], "on_unmeasured": "HOLD"}).encode()
        self.assertIn("soft_winner=aa\n", tds.evaluate("select", raw2)[1])

    def test_self_term_does_not_change_winner(self):
        for c in CASES:
            if c["name"].startswith("select/") and c["exit"] != 2:
                d = _jl(os.path.join(FIX, c["argv"][1][1:]))
                ids = [x["id"] for x in d["candidates"]]
                scores = dict(p.split(":") for p in c["stdout"].split("soft_scores=")[1].split("\n")[0].split(","))
                n = len(ids)
                adj = [Fraction(scores[i]) - Fraction(1, n) for i in ids]
                best = max(Fraction(scores[i]) for i in ids)
                self.assertEqual([a == best - Fraction(1, n) for a in adj], [Fraction(scores[i]) == best for i in ids])

    def test_with_self_pairs_flips_verdict(self):
        d = _jl(os.path.join(FIX, "ambiguity/with_self_pairs_flip.json"))
        w = len(d["window"])
        biased = 1 - Fraction(0 * 2 + w, w * w)
        self.assertTrue(biased <= tds.to_fraction(d["threshold"]))
        self.assertTrue(self.out("ambiguity/with_self_pairs_flip").startswith("ESCALATE"))


class Grammar(unittest.TestCase):
    def test_rational_rejects(self):
        for s in ["0.5", "1e2", " 1", "1 ", "1\n", "1_0/3", "+1/2", "\u0661", "-0", "1/0", "01", "", "1/", "/2", "-0/3"]:
            with self.assertRaises(tds.Deny) as cm:
                tds.check_number(s)
            self.assertEqual(cm.exception.code, "bad_number", s)
        for s in ["nan", "NaN", "inf", "-inf", "Infinity", "+INF"]:
            with self.assertRaises(tds.Deny) as cm:
                tds.check_number(s)
            self.assertEqual(cm.exception.code, "non_finite")
        for s in ["0", "1", "-1/2", "0/7", "9" * 30 + "/" + "9" * 30]:
            tds.check_number(s)
            tds.check_digits(s)
        self.assertEqual(tds.to_fraction("-6/4"), Fraction(-3, 2))

    def test_no_fraction_of_raw_string_in_source(self):
        tree = ast.parse(_rd(os.path.join(HERE, "tds.py"), encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Fraction":
                for a in node.args:
                    self.assertFalse(isinstance(a, ast.Name) and a.id == "s")

    def test_no_backdoors(self):
        src = _rd(os.path.join(HERE, "tds.py"), encoding="utf-8")
        for word in ("environ", "getenv", "argparse"):
            self.assertNotIn(word, src)


class Boundaries(unittest.TestCase):
    def out(self, name):
        return next(c for c in CASES if c["name"] == name)

    def zdist(self, rel):
        d = _jl(os.path.join(FIX, rel))
        return d["m"], [(tds.to_fraction(x["z"]), tds.to_fraction(x["p"])) for x in d["z_dist"]]

    def test_h1_bit_budget_cap_and_cap_plus_one(self):
        self.assertEqual(tds.BIT_BUDGET, 1 << 18)
        self.assertEqual(tds.snr_bit_cost(*self.zdist("caps/snr_bits_262144.json")), tds.BIT_BUDGET)
        self.assertEqual(tds.snr_bit_cost(*self.zdist("caps/snr_bits_262145.json")), tds.BIT_BUDGET + 1)
        self.assertEqual(self.out("caps/snr_bits_262144")["exit"], 0)
        self.assertTrue(self.out("caps/snr_bits_262144")["stdout"].startswith("HEALTHY"))
        self.assertEqual(self.out("caps/snr_bits_262145")["stderr"].split(":")[0], "DENY over_cap")

    def test_h1_multi_prime_explosion_is_over_cap(self):
        m, zd = self.zdist("latency/snr_m1000_63_primes.json")
        self.assertEqual(m, 1000)
        self.assertEqual(len({z.denominator for z, _ in zd}), 64)
        self.assertGreater(tds.snr_bit_cost(m, zd), 20 * tds.BIT_BUDGET)
        self.assertEqual(self.out("latency/snr_m1000_63_primes")["stderr"].split(":")[0], "DENY over_cap")

    def test_l1_huge_boundary(self):
        self.assertEqual(tds.BIG_BITS, 13000)
        for base, bits in ((8192, 13000), (8193, 13001)):
            self.assertEqual((base ** 1000 - 1).bit_length(), bits)
        self.assertIn("hard_snr=1/%d\n" % (8192 ** 1000 - 1), self.out("caps/huge_13000_bits")["stdout"])
        self.assertIn("hard_snr=huge:1b/13001b\n", self.out("caps/huge_13001_bits")["stdout"])
        self.assertEqual(tds.fmt(Fraction(1, 1 << 12999)), "1/" + str(1 << 12999))
        self.assertEqual(tds.fmt(Fraction(1, 1 << 13000)), "huge:1b/13001b")

    def test_m1_depth_scanner_matches_regex_form(self):
        self.assertTrue(depth_checks(tds))
        self.assertEqual(tds._depth('["a[[[" ]'), 1)
        self.assertEqual(tds._depth('["' + "x[" * 5), 6)


class Latency(unittest.TestCase):
    def test_worst_admitted_and_rejected_inputs_finish_under_one_second(self):
        seen = 0
        for c in CASES:
            if not c["name"].startswith("latency/"):
                continue
            argv = [os.path.join(FIX, a[1:]) if a.startswith("@") else a for a in c["argv"]]
            t0 = time.perf_counter()
            got = tds.run(argv)
            dt = time.perf_counter() - t0
            self.assertEqual(got, (c["exit"], c["stdout"], c["stderr"]))
            self.assertLess(dt, 1.0, c["name"])
            seen += 1
        self.assertEqual(seen, 2)

    def test_escape_chain_is_65_kb_and_bad_json(self):
        path = os.path.join(FIX, "latency/escape_chain_65402_bytes.json")
        raw = _rd(path, mode="rb")
        self.assertEqual(len(raw), 65402)
        self.assertTrue(raw.startswith(b'["' + bytes([92, 34])))
        t0 = time.perf_counter()
        code, out, err = tds.evaluate("select", raw)
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertEqual((code, out, err.split(":")[0]), (2, "", "DENY bad_json"))

    def test_budget_edge_input_finishes_under_one_second(self):
        raw = _rd(os.path.join(FIX, "caps/snr_bits_262144.json"), mode="rb")
        t0 = time.perf_counter()
        self.assertEqual(tds.evaluate("snr", raw)[0], 0)
        self.assertLess(time.perf_counter() - t0, 1.0)


class Injection(unittest.TestCase):
    def test_invariant_violated_by_injection(self):
        self.assertTrue(injection_checks(tds))


class Hygiene(unittest.TestCase):
    def test_zero_stem_hits(self):
        total = 0
        for p in tree_files():
            total += stem_hits(_rd(p, mode="rb").decode("latin-1"))
            total += stem_hits(os.path.relpath(p, os.path.dirname(HERE)))
            if p.endswith(".py"):
                for node in ast.walk(ast.parse(_rd(p, encoding="utf-8"))):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        total += stem_hits(node.value)
        self.assertEqual(total, 0)

    def test_hashed_detector_is_live(self):
        probe = bytes([112, 97, 115, 115]).decode()
        self.assertEqual(stem_hits("x " + probe + "ed y"), 1)

    def test_no_bytecode_or_markers(self):
        for p in tree_files():
            self.assertFalse(p.endswith(".pyc"))
            self.assertNotIn("__pycache__", p)
            data = _rd(p, mode="rb")
            self.assertNotIn(b"=" * 7 + b"\n", data)


if __name__ == "__main__":
    unittest.main()
