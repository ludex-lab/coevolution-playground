"""W62 v2 mutants: the v1 gauntlet (mutants.py, unchanged) plus mutants for the other readings of FIX1-FIX3.
Each mutant edits empty_handoff.py source once, in memory, and runs in a fresh child. KILLED = a probe differs from
the unmutated control on exit code, stdout, stderr, reader output or packet lists; NOT APPLIED if the search text is
missing; a crash is reported, never a kill. Probe outputs go to a sibling folder outside each mutant folder.
Usage: python3 -I -B mutants_v2.py --out DIR (new empty folder outside this script folder). Writes DIR/mutants_v2.out."""
import json, os, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, H)
import mutants as M
EXTRA = [
 ("V01 replay walks by empty packet content (FIX1 other reading)",
  'while j >= 0 and hops[j]["empty"] and back > 0:', 'while j >= 0 and not outs[j] and back > 0:'),
 ("V02 carry skips drop on EMPTY hops (FIX2 other reading)",
  'if hp["drop"] and out:', 'if hp["drop"] and out and not (hp["empty"] and carry_empty):'),
 ("V03 replay re-applies drops after landing hop (FIX3 other reading)",
  '    for hp in hops[j + 1:]:\n        for k, it in hp["ev"]:\n            if k == "open": s.add(it)\n            else: s.discard(it)\n    return s',
  '    for hp in hops[j + 1:]:\n        for k, it in hp["ev"]:\n            if k == "open": s.add(it)\n            else: s.discard(it)\n        if hp["drop"] and s: s.discard(min(s))\n    return s'),
 ("V04 replay stops at hop 0 instead of going before it (F9)",
  'while j >= 0 and hops[j]["empty"] and back > 0:', 'while j > 0 and hops[j]["empty"] and back > 0:'),
]
PROBE_EXTRA = r'''
import json, os, sys
sys.path.insert(0, os.environ["W62_DIR"])
import empty_handoff as E
def chain(spec): return [{"ev": ev, "empty": e, "drop": d} for ev, e, d in spec]
F, T = False, True
fx = {"f7": (chain([([["open", 0]], F, F), ([], F, F), ([], F, F), ([], T, F), ([], F, F)]), 2),
      "f8": (chain([([["open", 0]], F, F), ([], F, F), ([], F, F), ([], F, F), ([], F, T)]), 2),
      "f9": (chain([([["open", 0], ["open", 1]], F, F), ([], T, T), ([], F, F), ([], F, F), ([], F, F)]), 2),
      "f10": (chain([([["open", 0], ["open", 1]], F, F), ([], F, F), ([], F, F), ([], F, F), ([], T, T)]), 2),
      "f11": (chain([([["open", 0]], T, F), ([], T, F), ([["open", 1]], T, F), ([], T, F), ([["resolve", 0]], T, F)]), 12),
      "f13": (chain([([["open", 0]], T, F), ([], T, F), ([["open", 1]], T, F), ([], T, F), ([], T, F)]), 12)}
res = {}
for n, (h, b) in fx.items():
    got, o1, o2 = E.readers(h, b)
    res[n] = [{r: sorted(got[r]) for r in E.READERS}, o1, o2]
print(json.dumps(res, sort_keys=True))
'''
def probe(folder, src):
    base = M.probe(folder, src)
    env = dict(os.environ, W62_DIR=folder)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE_EXTRA], capture_output=True, env=env)
    if r.returncode != 0:
        return {"crash_extra": r.stderr.decode()[-300:]}
    base = dict(base); base["extra"] = json.loads(r.stdout)
    return base

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage mutants_v2.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep) or (os.path.lexists(out) and os.listdir(out)):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    os.makedirs(out)
    src = M.SRC
    base = probe(os.path.join(out, "control"), src)
    L = ["== W62 v2 mutants: v1 set M01-M16 plus V01-V04; probes add boundary fixtures f7-f13"]; killed = 0
    allm = list(M.MUT) + EXTRA
    for i, (name, a, b) in enumerate(allm):
        if src.count(a) != 1:
            L.append(f"   {name:66s} NOT APPLIED"); continue
        got = probe(os.path.join(out, f"m{i:02d}"), src.replace(a, b))
        if any(k.startswith("crash") for k in got):
            L.append(f"   {name:66s} CRASH (not a kill)"); continue
        diff = []
        for k in base:
            if k == "extra":
                diff += ["extra." + e for e in base[k] if base[k][e] != got[k].get(e)]
            elif base[k] != got.get(k):
                diff.append(k)
        if diff:
            killed += 1; L.append(f"   {name:66s} KILLED | differs on {','.join(sorted(diff))}")
        else:
            L.append(f"   {name:66s} SURVIVED")
    L.append(f"mutants killed: {killed}/{len(allm)}")
    open(os.path.join(out, "mutants_v2.out"), "x").write("\n".join(L) + "\n"); print("\n".join(L)); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
