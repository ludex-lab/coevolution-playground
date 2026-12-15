"""Tests for fairness.py, render_card.py and demo.py. Every check runs in process (so mutants.py can swap a
module), offline, and no test reads the wall clock."""

import ast
import hashlib
import io
import itertools
import json
import os
import random
import tempfile
import unittest

import demo
import fairness as F
import mutants
import render_card

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
DECLARED = os.path.join(HERE, "declared.json")
RANDOM_SEED = 20261211
RANDOM_CASES = 2000
EXPECTED = {
    "fair_case": ("FAIR solving_triples=1 worlds=48 items=9", 0),
    "contradiction_case": ("ESCALATE contradiction survivors=0", 1),
    "ambiguous_case": ("HOLD ambiguous survivors=2", 1),
    "wrong_answer_case": ("ESCALATE answer_not_derivable derived=q_object=lantern,q_person=Dovik,q_place=boathouse", 1),
    "tell_case": ("HOLD tell_clue=m1", 1),
    "independent_slots_case": ("HOLD slot_tell=m1:q_a", 1),
    "two_clue_case": ("HOLD solvable_with_fewer=2 subset=m1,p1", 1),
    "channel_not_needed_case": ("HOLD channel_not_needed=txn", 1),
    "no_three_clue_path_case": ("HOLD no_three_clue_path", 1),
    "boundary_18_items_256_worlds": ("FAIR solving_triples=1 worlds=256 items=18", 0),
}
# sha256 of each lower-case stem that must never appear; the stems themselves are not written in this folder.
BANNED_DIGESTS = {
    "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9",
    "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f",
    "74e21680eac7385ca408cb01878465fd693b37e58eb0c0c32663a2d8f15d8136",
    "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c",
    "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9",
    "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd",
    "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f",
    "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9",
    "c52ddf65534b7b46035084358ab7902be4bfef220bdb503ac7039cc861905b05",
    "e9671acd244849c57167c658fa2f969752048f7ab184a3dcf5c46cb4d56ae124",
    "2cc974af6afc822c42a4e914df05c697348b80420941f6b27561b2bf688587b7",
    "c50ae74cbe61b2124a4b27fff3a4ca2c6e90530907d4939ddd467fbe2ab0f5b8",
    "d70b8e28e0ce87164f95f8144e86fc9f3bb2ceb1b8c8f765683ab95f70ffd867",
    "d3ac25ddc7ba9779c0556d543e4994d158e16a5a359347a1321dd236f1af0b67",
}
BANNED_LENGTHS = (3, 4, 5, 6, 7, 10, 12)


def fx(name):
    return os.path.join(FX, name + ".json")


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = F.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def load(name):
    return F.load(fx(name), DECLARED)


def without(case, iid):
    return dict(case, items=[x for x in case["items"] if x["id"] != iid])


def bitmask_count(raw_case, ids):
    """Second filter, independent of fairness.py: per-slot bitmasks built from the raw JSON atoms."""
    slots = raw_case["slots"]
    masks = {s: (1 << len(c)) - 1 for s, c in slots.items()}
    for item in raw_case["items"]:
        if item["id"] not in ids:
            continue
        for atom in item["facts"]:
            for kind, body in atom.items():
                for s, val in body.items():
                    if kind == "eliminate":
                        for v in val:
                            masks[s] &= ~(1 << slots[s].index(v))
                    else:
                        masks[s] &= 1 << slots[s].index(val)
    count = 1
    for m in masks.values():
        count *= bin(m).count("1")
    return count


def subsets(ids, upto=3):
    for k in range(upto + 1):
        for combo in itertools.combinations(sorted(ids), k):
            yield combo


def random_case(rng, k):
    nslots = rng.randrange(1, 4)
    while True:
        sizes = [rng.randrange(2, 5) for _ in range(nslots)]
        prod = 1
        for s in sizes:
            prod *= s
        if prod <= 36:
            break
    slots = {"s%d" % i: ["v%d_%d" % (i, j) for j in range(n)] for i, n in enumerate(sizes)}
    items = []
    for j in range(rng.randrange(3, 6)):
        facts = []
        for _ in range(rng.randrange(1, 3)):
            s = rng.choice(sorted(slots))
            if rng.randrange(3) == 0:
                facts.append({"require": {s: rng.choice(slots[s])}})
            else:
                facts.append({"eliminate": {s: rng.sample(slots[s], rng.randrange(1, len(slots[s])))}})
        items.append({"id": "i%d" % j, "channel": rng.choice(F.CHANNELS), "time": "%02d:%02d" % (rng.randrange(24), rng.randrange(60)),
                      "text": "random trace %d" % j, "facts": facts})
    answer = {s: rng.choice(c) for s, c in slots.items()}
    return {"title": "random case %d" % k, "slots": slots, "answer": answer, "items": items}


class FairCaseTests(unittest.TestCase):
    def test_fair_case_is_fair_and_exits_0(self):
        code, out, err = call(fx("fair_case"), DECLARED)
        self.assertEqual((code, out, err), (0, "FAIR solving_triples=1 worlds=48 items=9\n", ""))
        case, _ = load("fair_case")
        self.assertEqual([len(c) for c in case["slots"].values()], [3, 4, 4])
        self.assertEqual(sorted(sum(1 for i in case["items"] if i["channel"] == c) for c in F.CHANNELS), [3, 3, 3])

    def test_deletion_matrix(self):
        case, declared = load("fair_case")
        matrix = {item["id"]: F.judge(without(case, item["id"]), declared)[0] for item in case["items"]}
        fair8 = "FAIR solving_triples=1 worlds=48 items=8"
        self.assertEqual(matrix, {"m1": "HOLD ambiguous survivors=2", "m2": fair8, "m3": fair8,
                                  "p1": "HOLD ambiguous survivors=2", "p2": fair8, "p3": fair8,
                                  "t1": "HOLD ambiguous survivors=2", "t2": fair8, "t3": fair8})
        decoys = [i for i, v in matrix.items() if v.startswith("FAIR")]
        essential = [i for i, v in matrix.items() if not v.startswith("FAIR")]
        self.assertGreaterEqual(len(decoys), 3)
        self.assertGreaterEqual(len(essential), 3)

    def test_solving_triples_pinned_and_cross_checked(self):
        for name, pinned in (("fair_case", 1), ("boundary_18_items_256_worlds", 1)):
            raw = json.loads(read(fx(name)))
            chan = {i["id"]: i["channel"] for i in raw["items"]}
            second = [t for t in itertools.combinations(sorted(chan), 3)
                      if {chan[i] for i in t} == set(F.CHANNELS) and bitmask_count(raw, set(t)) == 1]
            self.assertEqual(len(second), pinned, name)
            self.assertIn("solving_triples=%d " % pinned, call(fx(name), DECLARED)[1])
        raw = json.loads(read(fx("fair_case")))
        self.assertEqual([t for t in itertools.combinations(sorted(i["id"] for i in raw["items"]), 3)
                          if bitmask_count(raw, set(t)) == 1], [("m1", "p1", "t1")])

    def test_answer_never_prunes_worlds(self):
        case, declared = load("fair_case")
        self.assertEqual(len(F.world_space(case)), 48)
        other, _ = load("wrong_answer_case")
        self.assertEqual(F.world_space(case), F.world_space(other))
        a, b = F.Survivors(case), F.Survivors(other)
        ids = [i["id"] for i in case["items"]]
        for combo in subsets(ids):
            self.assertEqual(a(combo), b(combo))
        for answer in itertools.product(*case["slots"].values()):
            self.assertEqual(len(F.world_space(dict(case, answer=answer))), 48)


class VerdictTests(unittest.TestCase):
    def test_every_fixture_stdout_whole(self):
        for name, (line, code) in EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(call(fx(name), DECLARED), (code, line + "\n", ""))

    def test_every_non_fair_code_is_reached_and_never_exits_0(self):
        codes = {EXPECTED[n][0].split()[1].split("=")[0] for n in EXPECTED if EXPECTED[n][1]}
        self.assertEqual(codes, {"contradiction", "ambiguous", "answer_not_derivable", "tell_clue", "slot_tell",
                                 "solvable_with_fewer", "channel_not_needed", "no_three_clue_path"})
        for line in ("HOLD x", "ESCALATE y"):
            self.assertEqual(F.exit_code(line), 1)
        self.assertEqual(F.exit_code("FAIR solving_triples=1"), 0)

    def test_declared_channel_order_does_not_matter(self):
        for order in itertools.permutations(F.CHANNELS):
            declared = F.parse_declared({"required_channels": list(order), "target_clue_count": 3,
                                         "tell_rule": F.TELL_RULE})
            for name, (line, _) in EXPECTED.items():
                self.assertEqual(F.judge(F.load(fx(name), DECLARED)[0], declared)[0], line)


class BoundaryTests(unittest.TestCase):
    def test_18_items_and_256_worlds_pass_validation(self):
        case, _ = load("boundary_18_items_256_worlds")
        self.assertEqual((len(case["items"]), len(F.world_space(case))), (18, 256))

    def test_19_items_and_257_worlds_are_denied(self):
        for name, code in (("too_many_items__19_items", "too_many_items"), ("too_many_worlds__257_worlds", "too_many_worlds")):
            rc, out, err = call(os.path.join(FX, "deny", name, "case.json"), DECLARED)
            self.assertEqual((rc, out), (2, ""))
            self.assertTrue(err.startswith("DENY %s: " % code), err)
        raw = json.loads(read(os.path.join(FX, "deny", "too_many_items__19_items", "case.json")))
        self.assertEqual(len(raw["items"]), 19)
        raw = json.loads(read(os.path.join(FX, "deny", "too_many_worlds__257_worlds", "case.json")))
        self.assertEqual(len(raw["slots"]["q_n"]), 257)


class DenyTests(unittest.TestCase):
    def test_every_deny_fixture_and_the_closed_code_set(self):
        names = sorted(os.listdir(os.path.join(FX, "deny")))
        self.assertEqual(len(names), 51)
        emitted = set()
        for name in names:
            with self.subTest(name=name):
                d = os.path.join(FX, "deny", name)
                argv = [os.path.join(d, a) for a in json.loads(read(os.path.join(d, "cmd.json")))["argv"]]
                code, out, err = call(*argv)
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(err.count("\n"), 1)
                want = name.split("__")[0]
                self.assertTrue(err.startswith("DENY %s: " % want), err)
                emitted.add(err.split()[1].rstrip(":"))
        self.assertEqual(len(F.DENY_CODES), 20)
        self.assertEqual(emitted, set(F.DENY_CODES))

    def test_time_format(self):
        for good in ("00:00", "09:05", "23:59"):
            self.assertTrue(F.TIME_RE.match(good))
        for bad in ("24:00", "7:5", "19:40:00", "19:60", "1905", " 19:05", "19:05\n"):
            self.assertFalse(F.TIME_RE.match(bad), bad)

    def test_timeout_setting_and_no_subprocess_in_the_core(self):
        self.assertEqual(F.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})
        tree = ast.parse(read(os.path.join(HERE, "fairness.py")))
        names = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(names & {"subprocess", "socket", "urllib", "os", "multiprocessing"}, set())


class CrossCheckTests(unittest.TestCase):
    def test_every_small_subset_of_every_valid_fixture(self):
        for name in EXPECTED:
            raw = json.loads(read(fx(name)))
            case, _ = load(name)
            surv = F.Survivors(case)
            full = set(surv([i["id"] for i in case["items"]]))
            for combo in subsets([i["id"] for i in case["items"]]):
                rest = surv(combo)
                self.assertEqual(len(rest), bitmask_count(raw, set(combo)), (name, combo))
                self.assertTrue(full <= set(rest))

    def test_2000_seeded_random_cases(self):
        rng = random.Random(RANDOM_SEED)
        checked = 0
        for k in range(RANDOM_CASES):
            raw = random_case(rng, k)
            case = F.parse_case(F.parse_bytes(json.dumps(raw).encode("utf-8"), "random"))
            surv = F.Survivors(case)
            ids = [i["id"] for i in raw["items"]]
            full = set(surv(ids))
            self.assertEqual(len(full), bitmask_count(raw, set(ids)))
            for combo in subsets(ids):
                rest = surv(combo)
                self.assertEqual(len(rest), bitmask_count(raw, set(combo)))
                self.assertTrue(full <= set(rest))
                checked += 1
        self.assertEqual(checked, 32592)


class CostTests(unittest.TestCase):
    def test_formula(self):
        self.assertEqual(F.formula(18, 256), 256 * (1 + 18 + 153 + 3 + 816))
        self.assertEqual(F.formula(18, 256), 253696)
        self.assertEqual(F.formula(9, 48), 6384)

    def test_counter_on_the_boundary_fixture(self):
        for name, n, w, pinned in (("boundary_18_items_256_worlds", 18, 256, 100096), ("fair_case", 9, 48, 3648)):
            case, declared = load(name)
            F.STATS["world_eval_calls"] = 0
            F.judge(case, declared)
            count = F.STATS["world_eval_calls"]
            self.assertEqual(count, pinned, name)
            self.assertLessEqual(count, F.formula(n, w))
            self.assertLessEqual(count, F.formula(18, 256))


class RenderTests(unittest.TestCase):
    def test_card_equals_the_render_and_hides_the_solution(self):
        out = io.StringIO()
        case = F.parse_case(F.parse_bytes(read(fx("fair_case"), "rb"), "case"))
        named = dict(case, answer=dict(zip(case["slots"], case["answer"])))
        card = render_card.render(named)
        self.assertEqual(card, read(os.path.join(HERE, "play_card.md")))
        self.assertEqual(card, render_card.render(named))
        low = card.lower()
        raw = json.loads(read(fx("fair_case")))
        for hidden in list(raw["answer"].values()) + list(raw["answer"]) + ["answer", "eliminate", "require",
                                                                            '"eliminate"', '"require"', "{"]:
            self.assertNotIn(hidden.lower(), low, hidden)
        for item in raw["items"]:
            self.assertIn(item["text"], card)

    def test_renderer_refuses_a_card_that_would_reveal(self):
        case = F.parse_case(F.parse_bytes(read(fx("fair_case"), "rb"), "case"))
        named = dict(case, answer=dict(zip(case["slots"], case["answer"])))
        self.assertEqual(render_card.leaks(named), [])
        leaky = dict(named, items=[dict(named["items"][0], text="Met Dovik at last.")] + named["items"][1:])
        self.assertEqual(render_card.leaks(leaky), [("m1", "Dovik")])


class DemoTests(unittest.TestCase):
    def test_demo_equals_transcript(self):
        buf = io.StringIO()
        demo.main(buf)
        self.assertEqual(buf.getvalue(), read(os.path.join(HERE, "transcript.md")))


class HygieneTests(unittest.TestCase):
    def hits(self, body):
        low = body.lower()
        found = []
        for size in BANNED_LENGTHS:
            grams = {low[i:i + size] for i in range(len(low) - size + 1)}
            found += sorted(g for g in grams if hashlib.sha256(g.encode("utf-8")).hexdigest() in BANNED_DIGESTS)
        return found

    def test_ast_string_constants_have_no_banned_stem(self):
        n = 0
        for dp, _, files in os.walk(HERE):
            for f in sorted(files):
                if f.endswith(".py"):
                    tree = ast.parse(read(os.path.join(dp, f)))
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Constant) and isinstance(node.value, str):
                            n += 1
                            self.assertEqual(self.hits(node.value), [], (f, node.value[:60]))
        self.assertGreater(n, 100)

    def test_file_names_and_contents_have_no_banned_stem(self):
        root = os.path.dirname(HERE)
        for dp, dirs, files in os.walk(root):
            for name in dirs + files:
                self.assertEqual(self.hits(name), [], name)
            for f in files:
                body = read(os.path.join(dp, f), "rb").decode("utf-8", "replace")
                self.assertEqual(self.hits(body), [], f)

    def test_declared_json_is_pinned(self):
        digest = hashlib.sha256(read(DECLARED, "rb")).hexdigest()
        self.assertIn("%s  declared.json\n" % digest, read(os.path.join(HERE, "SHA256SUMS")))
        self.assertIn(digest, read(os.path.join(HERE, "README.md")))
        self.assertEqual(sorted(json.loads(read(DECLARED))), sorted(F.DECLARED_KEYS))

    def test_readme_notice_and_day_readme(self):
        readme = read(os.path.join(HERE, "README.md"))
        for phrase in ("on_unmeasured", "fun", "prose", "closed-world", "cross-slot", "Ieum", "Yeoul"):
            self.assertIn(phrase, readme)
        notice = read(os.path.join(HERE, "NOTICE"))
        for phrase in ("https://www.mk.co.kr/news/it/12229083", "2026.12.08 17:39 KST", "최근도 기자",
                       "인터페이스 게임 뜬다", "은행 거래 내역과 SNS 게시물도 중요한 단서다.",
                       "흩어진 정보를 조합하다 보면 스마트폰 주인에게 무슨 일이 일어났는지 조금씩 드러난다.",
                       "앱위너스", "UNVERIFIED", "idea only"):
            self.assertIn(phrase, notice)
        day = read(os.path.join(HERE, "..", "README.md"))
        footer = "Do not merge experiment PRs without Ork review."
        self.assertEqual(day.count(footer), 1)
        self.assertTrue(day.endswith(footer + "\n") and not day.endswith("\n\n"))
        rows = [line for line in day.splitlines() if line.startswith("- ")]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].startswith("- [w49-phone-trace-fairness](w49-phone-trace-fairness/)"))
        self.assertIn("Track: 창작·놀이", rows[0])
        self.assertFalse(any(line.startswith(("<<<<<<<", "=======", ">>>>>>>")) for line in day.splitlines()))


def mini(slots, items, answer):
    """Build and judge a small inline case; items are (id, channel, facts) triples."""
    raw = {"title": "mini case", "slots": slots, "answer": answer,
           "items": [{"id": i, "channel": c, "time": "10:00", "text": "trace " + i, "facts": f} for i, c, f in items]}
    case = F.parse_case(F.parse_bytes(json.dumps(raw).encode("utf-8"), "mini"))
    return F.judge(case, load("fair_case")[1])[0]


def padded(path, size):
    """The file's bytes followed by spaces (valid JSON whitespace) up to exactly `size` bytes."""
    data = read(path, "rb")
    assert len(data) <= size
    return data + b" " * (size - len(data))


class ByteLimitTests(unittest.TestCase):
    def run_case(self, case_bytes=None, declared_bytes=None):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, data, src in (("case.json", case_bytes, fx("fair_case")), ("declared.json", declared_bytes, DECLARED)):
                paths.append(os.path.join(tmp, name))
                with open(paths[-1], "wb") as fh:
                    fh.write(read(src, "rb") if data is None else data)
            return call(*paths)

    def test_case_of_exactly_65536_bytes_is_read_and_65537_is_denied(self):
        self.assertEqual(F.MAX_BYTES, 65536)
        ok = padded(fx("fair_case"), 65536)
        self.assertEqual(len(ok), 65536)
        self.assertEqual(self.run_case(case_bytes=ok), (0, "FAIR solving_triples=1 worlds=48 items=9\n", ""))
        code, out, err = self.run_case(case_bytes=padded(fx("fair_case"), 65537))
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "DENY oversized: case is 65537 bytes, over 65536\n")

    def test_declared_of_exactly_65536_bytes_is_read_and_65537_is_denied(self):
        self.assertEqual(self.run_case(declared_bytes=padded(DECLARED, 65536))[0], 0)
        code, out, err = self.run_case(declared_bytes=padded(DECLARED, 65537))
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "DENY oversized: declared is 65537 bytes, over 65536\n")

    def test_the_committed_oversized_fixture_is_exactly_one_byte_over(self):
        self.assertEqual(len(read(os.path.join(FX, "deny", "oversized__case", "case.json"), "rb")), 65537)


class DeepNestingTests(unittest.TestCase):
    def run_bytes(self, case_bytes, declared_bytes):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, data in (("case.json", case_bytes), ("declared.json", declared_bytes)):
                paths.append(os.path.join(tmp, name))
                with open(paths[-1], "wb") as fh:
                    fh.write(data)
            try:
                return call(*paths)
            except RecursionError:
                self.fail("deeply nested JSON escaped as a RecursionError")

    def test_deeply_nested_case_is_bad_json_not_a_crash(self):
        good = read(DECLARED, "rb")
        for depth, closed in ((30000, False), (30000, True), (32000, True)):
            data = b"[" * depth + (b"]" * depth if closed else b"")
            self.assertLess(len(data), F.MAX_BYTES)
            code, out, err = self.run_bytes(data, good)
            self.assertEqual((code, out), (2, ""), depth)
            self.assertEqual(err, "DENY bad_json: case cannot be parsed (RecursionError)\n")

    def test_deeply_nested_declared_is_bad_json_not_a_crash(self):
        good = read(fx("fair_case"), "rb")
        for depth, closed in ((30000, False), (30000, True), (32000, True)):
            data = b"[" * depth + (b"]" * depth if closed else b"")
            code, out, err = self.run_bytes(good, data)
            self.assertEqual((code, out), (2, ""), depth)
            self.assertEqual(err, "DENY bad_json: declared cannot be parsed (RecursionError)\n")

    def test_the_committed_fixtures_are_deeply_nested(self):
        d = os.path.join(FX, "deny")
        self.assertEqual(read(os.path.join(d, "bad_json__deep_nesting_case", "case.json"), "rb"), b"[" * 30000)
        self.assertEqual(read(os.path.join(d, "bad_json__deep_nesting_declared", "declared.json"), "rb"),
                         b"[" * 30000 + b"]" * 30000)
        for name in ("bad_json__deep_nesting_case", "bad_json__deep_nesting_declared"):
            argv = [os.path.join(d, name, a) for a in json.loads(read(os.path.join(d, name, "cmd.json")))["argv"]]
            try:
                code, out, err = call(*argv)
            except RecursionError:
                self.fail(name)
            self.assertEqual((code, out, err.count("\n")), (2, "", 1))
            self.assertTrue(err.startswith("DENY bad_json: "), err)


class OneLineTests(unittest.TestCase):
    def test_a_newline_in_a_path_cannot_make_a_second_stderr_line(self):
        for argv, tail in (
            (["no\nsuch.json", DECLARED], "case file no\\nsuch.json cannot be read\n"),
            ([fx("fair_case"), "gone\r\nfile.json"], "declared file gone\\r\\nfile.json cannot be read\n"),
        ):
            code, out, err = call(*argv)
            self.assertEqual((code, out), (2, ""))
            self.assertEqual(err, "DENY missing_file: " + tail)
            self.assertEqual(len(err.splitlines()), 1)

    def test_other_line_breaking_characters_are_escaped_too(self):
        code, out, err = call(fx("fair_case"), "a\x0bb\x85c\u2028d.json")
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "DENY missing_file: declared file a\\x0bb\\x85c\\u2028d.json cannot be read\n")
        self.assertEqual(F.one_line("plain text, 한글 stays"), "plain text, 한글 stays")
        self.assertEqual(F.one_line("a\nb"), "a\\nb")


class TieBreakTests(unittest.TestCase):
    def test_tell_clue_reports_the_smallest_id(self):
        slots = {"q_a": ["x", "y"]}
        items = [("b2", "photo", [{"require": {"q_a": "x"}}]), ("a1", "msg", [{"require": {"q_a": "x"}}]),
                 ("c3", "txn", [{"require": {"q_a": "x"}}])]
        self.assertEqual(mini(slots, items, {"q_a": "x"}), "HOLD tell_clue=a1")

    def test_fewer_than_three_reports_the_first_pair(self):
        slots = {"q_a": ["a1", "a2", "a3"], "q_b": ["b1", "b2", "b3"]}
        cut = lambda a, b: [{"eliminate": {"q_a": [a]}}, {"eliminate": {"q_b": [b]}}]
        items = [("i3", "txn", cut("a3", "b3")), ("i1", "msg", cut("a2", "b2")), ("i2", "photo", cut("a3", "b3"))]
        self.assertEqual(mini(slots, items, {"q_a": "a1", "q_b": "b1"}), "HOLD solvable_with_fewer=2 subset=i1,i2")

    def test_slot_tell_reports_the_smallest_id_and_slot(self):
        slots = {"q_a": ["a1", "a2"], "q_b": ["b1", "b2", "b3"]}
        items = [("z9", "txn", [{"require": {"q_b": "b1"}}]), ("m5", "msg", [{"require": {"q_a": "a1"}}])]
        self.assertEqual(mini(slots, items, {"q_a": "a1", "q_b": "b1"}), "HOLD slot_tell=m5:q_a")


class SlotTellPositionTests(unittest.TestCase):
    SLOTS = {"q_a": ["a1", "a2", "a3"], "q_b": ["b1", "b2", "b3"], "q_c": ["c1", "c2", "c3"]}

    def case(self, target):
        """One item pins `target` alone; every other slot is pinned only by two items together."""
        items = [("s1", "msg", [{"require": {target: target[2:] + "1"}}])]
        for slot in sorted(self.SLOTS):
            if slot != target:
                items.append(("x" + slot[2:] + "1", "photo", [{"eliminate": {slot: [slot[2:] + "2"]}}]))
                items.append(("x" + slot[2:] + "2", "txn", [{"eliminate": {slot: [slot[2:] + "3"]}}]))
        return mini(self.SLOTS, items, {"q_a": "a1", "q_b": "b1", "q_c": "c1"})

    def test_a_slot_tell_is_found_on_the_first_middle_and_last_slot(self):
        for slot in ("q_a", "q_b", "q_c"):
            self.assertEqual(self.case(slot), "HOLD slot_tell=s1:%s" % slot)


class AnswerMappingTests(unittest.TestCase):
    SLOTS = {"q_a": ["x", "y"], "q_b": ["x", "y"]}
    ITEMS = [("i1", "msg", [{"require": {"q_a": "x"}}]), ("i2", "txn", [{"require": {"q_b": "y"}}])]

    def test_swapped_values_on_two_slots_are_not_the_derived_answer(self):
        self.assertEqual(mini(self.SLOTS, self.ITEMS, {"q_a": "y", "q_b": "x"}),
                         "ESCALATE answer_not_derivable derived=q_a=x,q_b=y")

    def test_the_matching_answer_passes_check_1_in_any_key_order(self):
        for answer in ({"q_a": "x", "q_b": "y"}, {"q_b": "y", "q_a": "x"}):
            self.assertEqual(mini(self.SLOTS, self.ITEMS, answer), "HOLD slot_tell=i1:q_a")


class MutantRunnerTests(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(mutants.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(mutants.is_killed("TIMEOUT"))

    def test_load_failure_is_a_crash_not_a_kill(self):
        self.assertEqual(mutants.classify(mutants.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertFalse(mutants.is_killed("CRASH"))

    def test_errors_only_is_a_crash(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")

    def test_missing_probe_is_runner_error_never_a_kill_or_crash(self):
        self.assertEqual(mutants.classify(1, '{"failures": 3, "errors": 0}\n', False, "m"), "RUNNER_ERROR")

    def test_failure_with_probe_is_a_kill(self):
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 1, "errors": 0}\n', False, "m"), "KILLED")
        self.assertEqual(mutants.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")
        self.assertEqual(mutants.TIMEOUT, {"seconds": 60, "on_expiry": "DENY"})


if __name__ == "__main__":
    unittest.main()
