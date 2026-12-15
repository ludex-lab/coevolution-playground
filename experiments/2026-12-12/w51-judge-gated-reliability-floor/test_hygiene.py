import ast
import hashlib
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAY = os.path.dirname(HERE)
# Stems are stored only as (length, sha256) so no stem is spelled out in this repo.
LETTER_STEMS = {
    (5, "410083735735a10e658a19edd1704e606c9dd112e225825b63fafeded766c8b9"),
    (4, "6ca7ea2feefc88ecb5ed6356ed963f47dc9137f82526fdd25d618ea626d0803f"),
    (6, "eee78d8bb5dcfc5092674a71cf7ccd6641fa2d2d6e6b9bb4e1ee34552f2a2850"),
    (6, "85441a43c7cb9f242a5c20c6648026689c795ad4e8321e215bf68d48fc9a4b1c"),
    (10, "36c1852b63947092f69e46964f3a7400e49d5749741af087f444f458e72b27c9"),
    (5, "6627835f988e2c5e50533d491163072d3f4f41f5c8b04630150debb3722ca2dd"),
    (7, "d2d2328e3359f3de3515871090d1316cbcdc5383204c204f9390788c3ef8618f"),
    (3, "fed5038bf2f427ab2ec84f85881f103c0e946e8d6252b8731f99ab0cb57729d9"),
    (9, "21a3230e03772a58aff1b3709a9e232850916337e1fba95c434076b6668c6e08"),
    (11, "8855783e9575f052584068cf43496fa1f05ca8b27ef510427fc961c3795580b3"),
}
RAW_STEMS = {
    (10, "c52ddf65534b7b46035084358ab7902be4bfef220bdb503ac7039cc861905b05"),
    (4, "e9671acd244849c57167c658fa2f969752048f7ab184a3dcf5c46cb4d56ae124"),
    (5, "2cc974af6afc822c42a4e914df05c697348b80420941f6b27561b2bf688587b7"),
    (12, "c50ae74cbe61b2124a4b27fff3a4ca2c6e90530907d4939ddd467fbe2ab0f5b8"),
    (4, "d70b8e28e0ce87164f95f8144e86fc9f3bb2ceb1b8c8f765683ab95f70ffd867"),
    (4, "d3ac25ddc7ba9779c0556d543e4994d158e16a5a359347a1321dd236f1af0b67"),
    (6, "fe14010b4fe83303852f0467c919ef9a7ca089b91e96e3aad7d426dd87079297"),
    (6, "4a3cdfae6f291c8f544daea5b72905cf9e74c1ed427d831ad0d7ca00c73c794d"),
    (4, "268ad70eb5bc4737a2ae28162cbca30118cc94520e49ef1ac5f72c85d3f2caa9"),
    (4, "ab274474a6aa82c100dddca63977facb556f66f489fb558c044a456f9ba919ce"),
    (6, "82e31d5020a88903aa9c5a6bff5c078ec3d0eb8946c04e0ba17b816f311eb633"),
    (8, "901bf84e75c67b2bee00c8bff9e762a0c1ab65a75933f51ad7963e5fc33dbd40"),
    (8, "cb234b9044ee51be2119f82f75ff3bd258d3b404a3dfbaf2a76492db19d5696d"),
    (8, "226f9e95eca7880a11501e8e7308b5947ae36c37f82e7a15bc606823ad5f0ca0"),
    (4, "2e79db8f9719a84b11d03542cf9640f7a31c011c6356dbd52726eac4cab9e64e"),
    (6, "bb5bc759491c6516e2f913f486d37d6eb3a90b14981cd3b4912b8d55c348d53b"),
    (9, "c983c585ac3c40d920834f96200066352ff58e323da4dadae1d948fb27e63f82"),
    (7, "a0c7ec73f6d7f2b4f3e6de3769d290d4f877ff97bad08b675f9abd0c8ee97dff"),
    (11, "d9d59fd91d9cfcb04165b83a1138f0e16a78b0cf72b16dd77b204775a6a113f4"),
    (6, "0cd8666848bf286d951c3d230e8b6e092fde03c3a080e3454467e496e7b14e78"),
    (6, "d548c5b83fa61d8e3bd86ad42a7ffea9b7c86e3f9d8095c1577d3e1270bb9420"),
    (6, "f77b12a53ece5f6b7050800bbdbf8cc5ebe87f1b1387cf739f243e43e2ce886b"),
    (4, "f9ccd92bb6af4cb45e43113867e61dab39a4e7a2a0a88980a940250637773199"),
}
CASE_STEMS = {
    (5, "25a2778c67ba986882a577479bff5aa3a854b34635d6647cdf11e08550169503"),
    (4, "1dd17190a2f261044d8e04d099db4ebe2754ff402e5c2b8b759498176ddd343a"),
    (3, "74b313a5c9bcb2a8b02b5695881c3990362690cef6b8e8f3fbd7c957a40922b3"),
    (13, "7e586044bc351417d9590e3447d17c0ab1687a7ba5c35b25267b27c6e1a51bed"),
}
LETTER_FIRST = 'ackpsw'
RAW_FIRST = '/<acdehjlmpsv'
CASE_FIRST = 'ACFK'
STDLIB = {"ast", "collections", "concurrent", "fractions", "hashlib", "itertools", "json", "math", "os", "random",
          "re", "shutil", "subprocess", "sys", "tempfile", "unittest"}


def hits(text, stems, first):
    lens = sorted(set(n for n, _ in stems))
    found = []
    for i, ch in enumerate(text):
        if ch not in first:
            continue
        for n in lens:
            if (n, hashlib.sha256(text[i:i + n].encode("utf-8")).hexdigest()) in stems:
                found.append(i)
    return found


def scan(text):
    low = text.lower()
    letters = re.sub(r"[^a-z]", "", low)
    return (hits(letters, LETTER_STEMS, LETTER_FIRST) + hits(low, RAW_STEMS, RAW_FIRST)
            + hits(text, CASE_STEMS, CASE_FIRST))


def all_files():
    out = [os.path.join(DAY, "README.md")]
    for dp, dn, fn in os.walk(HERE):
        dn.sort()
        out += [os.path.join(dp, f) for f in sorted(fn)]
    return out


class Hygiene(unittest.TestCase):
    def test_no_banned_stems_in_contents_or_names(self):
        for p in all_files():
            rel = os.path.relpath(p, DAY)
            self.assertEqual(scan(rel), [], rel)
            with open(p, "rb") as fh:
                text = fh.read().decode("utf-8", "replace")
            self.assertEqual(scan(text), [], rel)

    def test_ast_string_constants(self):
        for p in all_files():
            if p.endswith(".py"):
                with open(p, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
                for s in consts:
                    self.assertEqual(scan(s), [], p)
                self.assertEqual(scan("".join(consts)), [], p)

    def test_stdlib_imports_only(self):
        for p in all_files():
            if p.endswith(".py"):
                with open(p, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                names = set()
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import):
                        names |= set(a.name.split(".")[0] for a in n.names)
                    elif isinstance(n, ast.ImportFrom) and n.module:
                        names |= {n.module.split(".")[0]}
                local = {"reliability_floor", "oracle", "sim", "corpus"}
                self.assertLessEqual(names - local, STDLIB, p)

    def test_no_bytecode_markers_or_exec_bits(self):
        for p in all_files():
            self.assertFalse(p.endswith(".pyc") or "__pycache__" in p, p)
            with open(p, "rb") as fh:
                data = fh.read()
            self.assertIsNone(re.search(rb"^(<{7}|>{7})", data, re.M), p)
            self.assertEqual(os.stat(p).st_mode & 0o111, 0, p)

    def test_day_readme(self):
        with open(os.path.join(DAY, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        footer = "Do not merge experiment PRs without Ork review."
        self.assertTrue(text.endswith(footer + "\n"))
        self.assertEqual(text.count(footer), 1)
        self.assertEqual(len([l for l in text.splitlines() if l.startswith("- [")]), 1)

    def test_sha256sums_lists_every_file(self):
        with open(os.path.join(HERE, "SHA256SUMS"), encoding="utf-8") as fh:
            listed = set(l.split("  ", 1)[1] for l in fh.read().splitlines())
        here = set(os.path.relpath(p, HERE) for p in all_files() if p.startswith(HERE + os.sep))
        self.assertEqual(listed, here - {"SHA256SUMS"})


if __name__ == "__main__":
    unittest.main()
