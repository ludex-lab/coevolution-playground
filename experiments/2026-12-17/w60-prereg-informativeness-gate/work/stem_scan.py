"""W60 stem gate (stdlib). Counts case-insensitive hits of every stem in raw/banned_stems.txt in the given files,
plus the folded three-letter token check: letters only, lower-cased, concatenated; a hit is IN-WORD only if the three letters
lie inside one [A-Za-z]+ run (cross-word hits are reported but not counted). Prints one line per file: '<file> <hits>'.
Also scans file names under the folder holding this script. Usage: python3 -B raw/stem_scan.py FILE..."""
import os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
STEMS = [l.strip() for l in open(os.path.join(H, "banned_stems.txt")) if l.strip()]
def count(path):
    t = open(path, encoding="utf-8", errors="replace").read(); n = 0
    for s in STEMS: n += len(re.findall(s, t, re.I))
    L = [(i, c) for i, c in enumerate(t) if c.isalpha()]; f = "".join(c for _, c in L).lower()
    for m in re.finditer("d" + "sh", f):
        a, b = L[m.start()][0], L[m.end() - 1][0]
        if re.fullmatch(r"[A-Za-z]+", t[a:b + 1]): n += 1
    return n
for p in sys.argv[1:]: print(os.path.basename(p), count(p))
names = 0
for dp, _, fs in os.walk(H):
    for f in fs:
        for s in STEMS:
            if re.search(s, f, re.I): names += 1
        if ("d" + "sh") in re.sub(r"[^A-Za-z]", "", f).lower(): names += 1
print("raw_filenames", names)
