"""Hygiene: banned stems (raw and folded), clean-room denylist (hex-encoded), day index (F14), no bytecode."""
import ast, hashlib, os, re, unittest
from w56_common import HERE

WORD = "70617373 616c6c6f77 766f74 656e73656d626c 6167677265676174 6d616a6f72697479 6a757279 6d756c74692d6a75646765 617070726f76 7065726d6974 6b656570 636c6f75646167656e74 736d697468 636865636b6572 706970 637572736f725f6167656e74 706970656661696c 6c6564676572 7369676e6564 70616964 6c6f67696e2d6761746564"
RAWS = "6769746875622e636f6d2f636f65766f6c7574696f6e2d6c6162 2f776f726b7370616365 2f746d70 2f686f6d65 3c646976 3c212d2d 3c3c3c3c3c3c3c 3e3e3e3e3e3e3e"
NUMS = "373632 312c313334 31313334 383125 323625 32365c25 302e373739 302e373734 333738 313932 342f39 352f39"
PHRASES = "736f6369616c2067726f757020696e64696361746f72 736f6369616c2067726f7570 726f627573746e65737320636865636b73 6576616c756174696f6e206d6f64756c6573 666f75722d666966746873 636f756e7465726661637475616c206576616c756174696f6e73 6576616c756174696f6e20636f6e66696775726174696f6e73 6173206d756368206173"
TITLE = "417265204576616c756174696f6e204f7574636f6d657320417274696661637473206f662044657369676e2043686f696365733f204c6573736f6e732066726f6d2041756469742053747564696573206f662047656e6572617469766520414920526573756d652053637265656e696e67"
BASE_BLOB = "652f84775b3684c2a60a6465000b93e04f8548b1"
FOOTER = "Do not merge experiment PRs without Ork review."


def dec(s):
    return [bytes.fromhex(x).decode() for x in s.split()]


def fold(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def stem_hits(text):
    lo = text.lower()
    fo = fold(text)
    hits = [s for s in dec(WORD) if s in lo or fold(s) in fo]
    hits += [s for s in dec(RAWS) if s in lo]
    return hits


def files():
    out = []
    for root, dirs, fs in os.walk(HERE):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(fs):
            out.append(os.path.join(root, f))
    return out


def day_readme():
    with open(os.path.join(HERE, "..", "README.md"), "rb") as fh:
        return fh.read()


def w56_rows(text):
    return [l for l in text.splitlines() if l.startswith("- [w56-eval-design-multiverse](w56-eval-design-multiverse/)")]


def clean_room_hits(text):
    t = text.replace(dec(TITLE)[0], "")
    hits = []
    for n in dec(NUMS):
        if re.search(r"(?<![0-9A-Za-z./,])" + re.escape(n) + r"(?![0-9A-Za-z]|[.,][0-9])", t):
            hits.append(n)
    lo = re.sub(r"\s+", " ", t.lower())
    hits += [p for p in dec(PHRASES) if p in lo]
    return hits


class TestHygiene(unittest.TestCase):
    def test_no_bytecode(self):
        for f in files():
            self.assertFalse(f.endswith(".pyc") or "__pycache__" in f, f)

    def test_banned_stems_files_and_names(self):
        for f in files():
            rel = os.path.relpath(f, HERE)
            self.assertEqual(stem_hits(rel), [], rel)
            with open(f, "rb") as fh:
                data = fh.read().decode("utf-8", "replace")
            self.assertEqual(stem_hits(data), [], rel)
            if f.endswith(".py"):
                for node in ast.walk(ast.parse(data)):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertEqual(stem_hits(node.value), [], rel)
                    if isinstance(node, ast.Name):
                        self.assertEqual(stem_hits(node.id), [], rel)

    def test_clean_room(self):
        for f in files():
            with open(f, "rb") as fh:
                data = fh.read().decode("utf-8", "replace")
            self.assertEqual(clean_room_hits(data), [], os.path.relpath(f, HERE))
        rows = w56_rows(day_readme().decode())
        self.assertEqual(clean_room_hits("\n".join(rows)), [])

    def test_day_index(self):
        data = day_readme()
        pre = data[:1547]
        self.assertEqual(hashlib.sha1(b"blob 1547\x00" + pre).hexdigest(), BASE_BLOB)
        text = data.decode()
        self.assertEqual(text.count("## Lab Dig 2"), 1)
        rows = w56_rows(text)
        self.assertEqual(len(rows), 1)
        self.assertIn("no real or demographic data", rows[0])
        self.assertEqual(stem_hits(rows[0]), [])
        self.assertEqual(text.count(FOOTER), 1)
        self.assertTrue(text.endswith("\n" + FOOTER + "\n"))
        for line in text.splitlines():
            self.assertFalse(line.startswith("<" * 7) or line.startswith(">" * 7) or line == "=" * 7)


if __name__ == "__main__":
    unittest.main()
