"""Hygiene: hashed stems over contents, folded letters, file names and AST strings; markers; stdlib only."""

import ast
import hashlib
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAY_README = os.path.join(os.path.dirname(HERE), "README.md")

# sha256 of each banned stem, keyed by length; the stems never appear in plain text.
RAW = {
    3: frozenset([
        "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9",
    ]),
    4: frozenset([
        "268ad70eb5bc4737a2ae28162cbca30118cc94520e49ef1ac5f72c85d3f2caa9",
        "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f",
        "d3ac25ddc7ba9779c0556d543e4994d158e16a5a359347a1321dd236f1af0b67",
        "d70b8e28e0ce87164f95f8144e86fc9f3bb2ceb1b8c8f765683ab95f70ffd867",
        "e9671acd244849c57167c658fa2f969752048f7ab184a3dcf5c46cb4d56ae124",
    ]),
    5: frozenset([
        "2cc974af6afc822c42a4e914df05c697348b80420941f6b27561b2bf688587b7",
        "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9",
        "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd",
    ]),
    6: frozenset([
        "0cd8666848bf286d951c3d230e8b6e092fde03c3a080e3454467e496e7b14e78",
        "4a3cdfae6f291c8f544daea5b72905cf9e74c1ed427d831ad0d7ca00c73c794d",
        "82e31d5020a88903aa9c5a6bff5c078ec3d0eb8946c04e0ba17b816f311eb633",
        "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c",
        "d548c5b83fa61d8e3bd86ad42a7ffea9b7c86e3f9d8095c1577d3e1270bb9420",
        "f77b12a53ece5f6b7050800bbdbf8cc5ebe87f1b1387cf739f243e43e2ce886b",
        "fe14010b4fe83303852f0467c919ef9a7ca089b91e96e3aad7d426dd87079297",
    ]),
    7: frozenset([
        "74e21680eac7385ca408cb01878465fd693b37e58eb0c0c32663a2d8f15d8136",
        "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f",
    ]),
    8: frozenset([
        "226f9e95eca7880a11501e8e7308b5947ae36c37f82e7a15bc606823ad5f0ca0",
        "901bf84e75c67b2bee00c8bff9e762a0c1ab65a75933f51ad7963e5fc33dbd40",
    ]),
    10: frozenset([
        "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9",
        "c52ddf65534b7b46035084358ab7902be4bfef220bdb503ac7039cc861905b05",
    ]),
    12: frozenset([
        "c50ae74cbe61b2124a4b27fff3a4ca2c6e90530907d4939ddd467fbe2ab0f5b8",
    ]),
}
FOLD = {
    3: frozenset([
        "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9",
    ]),
    4: frozenset([
        "268ad70eb5bc4737a2ae28162cbca30118cc94520e49ef1ac5f72c85d3f2caa9",
        "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f",
    ]),
    5: frozenset([
        "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9",
        "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd",
    ]),
    6: frozenset([
        "0cd8666848bf286d951c3d230e8b6e092fde03c3a080e3454467e496e7b14e78",
        "4a3cdfae6f291c8f544daea5b72905cf9e74c1ed427d831ad0d7ca00c73c794d",
        "82e31d5020a88903aa9c5a6bff5c078ec3d0eb8946c04e0ba17b816f311eb633",
        "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c",
        "d548c5b83fa61d8e3bd86ad42a7ffea9b7c86e3f9d8095c1577d3e1270bb9420",
        "f77b12a53ece5f6b7050800bbdbf8cc5ebe87f1b1387cf739f243e43e2ce886b",
        "fe14010b4fe83303852f0467c919ef9a7ca089b91e96e3aad7d426dd87079297",
    ]),
    7: frozenset([
        "74e21680eac7385ca408cb01878465fd693b37e58eb0c0c32663a2d8f15d8136",
        "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f",
    ]),
    8: frozenset([
        "226f9e95eca7880a11501e8e7308b5947ae36c37f82e7a15bc606823ad5f0ca0",
        "901bf84e75c67b2bee00c8bff9e762a0c1ab65a75933f51ad7963e5fc33dbd40",
    ]),
    9: frozenset([
        "21a3230e03772a58aff1b3709a9e232850916337e1fba95c434076b6668c6e08",
    ]),
    10: frozenset([
        "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9",
    ]),
    11: frozenset([
        "8855783e9575f052584068cf43496fa1f05ca8b27ef510427fc961c3795580b3",
    ]),
}

STDLIB_NAMES = {"ast", "collections", "concurrent", "hashlib", "itertools", "json", "os", "random", "re",
                "shutil", "subprocess", "sys", "tempfile", "unittest"}
LOCAL = {"licensor", "oracle", "fixtures", "corpus", "mutants", "demo", "run_all"}


def files():
    out = []
    for root, dirs, names in os.walk(HERE):
        for name in names:
            out.append(os.path.join(root, name))
    if os.path.isfile(DAY_README):
        out.append(DAY_README)
    return sorted(out)


def fold(text):
    return re.sub(r"[^a-z]", "", text.lower())


def hits(texts, table):
    found = 0
    for length, digests in table.items():
        subs = set()
        for text in texts:
            subs.update(text[i:i + length] for i in range(len(text) - length + 1))
        found += sum(1 for s in subs if hashlib.sha256(s.encode("utf-8", "surrogatepass")).hexdigest() in digests)
    return found


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class Hygiene(unittest.TestCase):
    def test_contents_raw(self):
        self.assertEqual(hits([read(p).lower() for p in files()], RAW), 0)

    def test_contents_folded(self):
        self.assertEqual(hits([fold(read(p)) for p in files()], FOLD), 0)

    def test_file_names(self):
        names = [os.path.relpath(p, os.path.dirname(HERE)) for p in files()]
        self.assertEqual(hits([n.lower() for n in names], RAW) + hits([fold(n) for n in names], FOLD), 0)

    def test_ast_strings(self):
        consts = []
        for p in files():
            if p.endswith(".py"):
                for node in ast.walk(ast.parse(read(p))):
                    if isinstance(node, ast.Constant) and type(node.value) is str:
                        consts.append(node.value)
        self.assertEqual(hits([c.lower() for c in consts], RAW) + hits([fold(c) for c in consts], FOLD), 0)

    def test_hash_table_detects_a_planted_stem(self):
        planted = "x" + chr(112) + chr(105) + chr(112) + "y"
        self.assertEqual(hits([fold(planted)], FOLD), 1)

    def test_no_conflict_markers(self):
        for p in files():
            text = read(p)
            self.assertNotIn("<" * 7, text, p)
            self.assertNotIn(">" * 7, text, p)

    def test_no_bytecode(self):
        for p in files():
            self.assertFalse(p.endswith(".pyc"), p)
            self.assertNotIn("__pycache__", p)

    def test_imports_stdlib_only(self):
        for p in files():
            if p.endswith(".py"):
                for node in ast.walk(ast.parse(read(p))):
                    names = []
                    if isinstance(node, ast.Import):
                        names = [a.name.split(".")[0] for a in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        names = [(node.module or "").split(".")[0]]
                    for name in names:
                        self.assertIn(name, STDLIB_NAMES | LOCAL, (p, name))

    def test_day_readme_footer_once_and_last(self):
        if not os.path.isfile(DAY_README):
            self.skipTest("day README not beside this folder")
        text = read(DAY_README)
        footer = "Do not merge experiment PRs without Ork review."
        self.assertEqual(text.count(footer), 1)
        self.assertTrue(text.endswith(footer + "\n"))
        self.assertFalse(text.endswith("\n\n"))
        rows = [ln for ln in text.splitlines() if ln.startswith("- [")]
        self.assertEqual([r.split("]")[0] for r in rows],
                         ["- [w51-judge-gated-reliability-floor", "- [w52-cot-evidence-licensor"])


if __name__ == "__main__":
    unittest.main()
