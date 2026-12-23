"""Mutant gauntlet for the W62 prototype. Each mutant edits empty_handoff.py source once, in memory, and is run
in a fresh child. A mutant is KILLED when a probe differs from the unmutated control on (exit code, stdout, stderr)
or on a hand-built fixture reader output; NOT APPLIED if the search text is missing; a crash is reported, never a kill.
Usage: python3 -I -B mutants.py --out DIR (new empty folder outside this script folder). Writes DIR/mutants.out."""
import json, os, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
SRC = open(os.path.join(H, "empty_handoff.py")).read()
SEED = "1298183283"
MUT = [
 ("M01 carry treats empty hops as wipes", 'if hp["empty"] and not carry_empty:', 'if hp["empty"]:'),
 ("M02 overwrite retains list on empty hops", 'if hp["empty"] and not carry_empty:', 'if False:'),
 ("M03 drop removes highest id", "out.discard(min(out))", "out.discard(max(out))"),
 ("M04 drop ignored", 'if hp["drop"] and out:', 'if False and out:'),
 ("M05 replay never walks back", 'while j >= 0 and hops[j]["empty"] and back > 0:', 'while False:'),
 ("M06 replay ignores back bound", 'while j >= 0 and hops[j]["empty"] and back > 0:', 'while j >= 0 and hops[j]["empty"]:'),
 ("M07 replay off by one (back+1)", 'while j >= 0 and hops[j]["empty"] and back > 0:', 'while j >= 0 and hops[j]["empty"] and back > -1:'),
 ("M08 fold ignores resolve", "def fold(hops):\n    s = set()\n    for hp in hops:\n        for k, it in hp[\"ev\"]:\n            if k == \"open\": s.add(it)\n            else: s.discard(it)", "def fold(hops):\n    s = set()\n    for hp in hops:\n        for k, it in hp[\"ev\"]:\n            if k == \"open\": s.add(it)"),
 ("M09 village label shift", "v = VILLAGES[c % 3]", "v = VILLAGES[(c + 1) % 3]"),
 ("M10 hidden counted when listed", "if it not in fin[r]:", "if it in fin[r]:"),
 ("M11 seed cap off by one", "2 ** SEED_BITS - 1)", "2 ** SEED_BITS)"),
 ("M12 chains cap off by one", "3, MAX_CHAINS)", "3, MAX_CHAINS + 3)"),
 ("M13 unicode digits accepted in ints", 'return len(s) > 0 and all("0" <= ch <= "9" for ch in s)', "return len(s) > 0 and all(ch.isdigit() for ch in s)"),
 ("M14 probability above 1 accepted", "if a > b:", "if False:"),
 ("M15 out guard removed", "if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep):", "if False:"),
 ("M16 back cap off by one", 'opts["back"] = parse_int(v, "back", 0, MAX_HOPS)', 'opts["back"] = parse_int(v, "back", 0, MAX_HOPS + 1)'),
]
PROBE = r'''
import json, sys, os, subprocess
sys.path.insert(0, os.environ["W62_DIR"])
import empty_handoff as E
D = os.environ["W62_OUT"]
runs = {"main": ["--out", D + "/m", "--seed", "1298183283"],
        "small": ["--out", D + "/s", "--seed", "7", "--chains", "30", "--back", "1"],
        "seed_cap_p1": ["--out", D + "/a", "--seed", "4294967296"],
        "chains_cap_p1": ["--out", D + "/b", "--seed", "1", "--chains", "5001"],
        "back_cap_p1": ["--out", D + "/c", "--seed", "1", "--back", "13"],
        "unicode": ["--out", D + "/d", "--seed", "\u0661"],
        "prob_gt1": ["--out", D + "/e", "--seed", "1", "--p-drop", "3/2"],
        "out_guard": ["--out", os.environ["W62_DIR"], "--seed", "1"]}
res = {}
for n, a in runs.items():
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(os.environ["W62_DIR"], "empty_handoff.py")] + a, capture_output=True)
    res[n] = [r.returncode, r.stdout.decode(), r.stderr.decode()]
def chain(spec): return [{"ev": ev, "empty": e, "drop": d} for ev, e, d in spec]
fx = {"f1": chain([([["open", 0]], False, False), ([], False, False), ([], True, False), ([], False, False), ([], False, False)]),
      "f2": chain([([["open", 0]], False, False), ([], False, False), ([], False, False), ([], False, False), ([], True, False)]),
      "f3": chain([([["open", 0]], False, False), ([], False, False), ([], True, False), ([], True, False), ([], True, False)]),
      "f5": chain([([["open", 0], ["open", 1]], False, False), ([], False, True), ([], False, False), ([], False, False), ([], False, False)]),
      "f6": chain([([["open", 2]], False, False), ([["resolve", 2]], False, False), ([], False, False), ([], False, False), ([], False, False)])}
for n, h in fx.items():
    for back in (1, 2):
        got, _, _ = E.readers(h, back)
        res[f"{n}_back{back}"] = {r: sorted(got[r]) for r in E.READERS}
print(json.dumps(res, sort_keys=True))
'''
def probe(folder, src):
    os.makedirs(folder); open(os.path.join(folder, "empty_handoff.py"), "w").write(src)
    env = dict(os.environ, W62_DIR=folder, W62_OUT=folder + "_runs")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE], capture_output=True, env=env)
    if r.returncode != 0:
        return {"crash": r.stderr.decode()[-300:]}
    return json.loads(r.stdout)

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage mutants.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or (os.path.lexists(out) and os.listdir(out)):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    os.makedirs(out)
    base = probe(os.path.join(out, "control"), SRC)
    L = ["== W62 mutants; probes: main run, small run, DENY boundaries, hand-built fixtures"]; killed = 0
    for i, (name, a, b) in enumerate(MUT):
        if SRC.count(a) != 1:
            L.append(f"   {name:42s} NOT APPLIED"); continue
        got = probe(os.path.join(out, f"m{i:02d}"), SRC.replace(a, b))
        diff = [k for k in base if base[k] != got.get(k)] if "crash" not in got else []
        if "crash" in got:
            L.append(f"   {name:42s} CRASH (not a kill)"); continue
        if diff:
            killed += 1; L.append(f"   {name:42s} KILLED | differs on {','.join(sorted(diff))}")
        else:
            L.append(f"   {name:42s} SURVIVED")
    L.append(f"mutants killed: {killed}/{len(MUT)}")
    open(os.path.join(out, "mutants.out"), "x").write("\n".join(L) + "\n"); print("\n".join(L)); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
