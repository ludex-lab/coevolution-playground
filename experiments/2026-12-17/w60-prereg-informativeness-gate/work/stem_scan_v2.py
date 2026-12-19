"""W60 v2 stem gate (stdlib), F11 applied to the W59 gate. Counts, per file:
raw = case-insensitive hits of the 14 stems in banned_stems.txt;
fold = hits of a stem in the letters-only, lower-cased text that are not already raw hits in the same span (a-z fold);
tok_inword = folded three-letter token inside one [A-Za-z]+ run; tok_cross = the same token across a word boundary (reported, not counted).
counted = raw + fold + tok_inword. Also scans file names under work/ (the folder holding this script).
Usage: python3 -I -B stem_scan_v2.py --out DIR FILE...  (--out new or empty, not work/). Writes DIR/stem_scan_v2.out."""
import os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: stem_scan_v2.py --out DIR FILE... ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or i + 2 >= len(args): usage("--out needs a value and at least one FILE")
OUTD = os.path.realpath(args[i + 1]); FILES = args[:i] + args[i + 2:]
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): usage("--out must not be work/ or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new or empty folder")
STEMS = [l.strip() for l in open(os.path.join(H, "banned_stems.txt")) if l.strip()]
def scan(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    raw = sum(len(re.findall(s, t, re.I)) for s in STEMS)
    L = [(k, c) for k, c in enumerate(t) if "a" <= c.lower() <= "z"]; f = "".join(c for _, c in L).lower()
    fold = 0
    for s in STEMS:
        fs = re.sub("[^a-z]", "", s.lower())
        for m in re.finditer(re.escape(fs), f):
            a, b = L[m.start()][0], L[m.end() - 1][0]
            if not re.search(s, t[a:b + 1], re.I): fold += 1
    inw = cross = 0
    for m in re.finditer("d" + "sh", f):
        a, b = L[m.start()][0], L[m.end() - 1][0]
        if re.fullmatch(r"[A-Za-z]+", t[a:b + 1]): inw += 1
        else: cross += 1
    return raw, fold, inw, cross
os.makedirs(OUTD, exist_ok=True)
lines = ["== W60 v2 stem gate (raw + a-z fold + in-word three-letter token counted; cross-word token reported only)"]
tot = 0
for p in FILES:
    raw, fold, inw, cross = scan(p); c = raw + fold + inw; tot += c
    lines.append(f"{os.path.relpath(p, os.path.dirname(H))} counted={c} raw={raw} fold={fold} tok_inword={inw} tok_cross={cross}")
names = 0
for dp, _, fs in os.walk(H):
    for fn in fs:
        letters = re.sub(r"[^A-Za-z]", "", fn).lower()
        names += sum(1 for s in STEMS if re.search(s, fn, re.I) or re.sub("[^a-z]", "", s.lower()) in letters)
        names += ("d" + "sh") in letters
lines.append(f"work_filenames counted={names}")
lines.append(f"total counted (files + names) = {tot + names}")
open(os.path.join(OUTD, "stem_scan_v2.out"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
