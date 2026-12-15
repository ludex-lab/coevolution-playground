"""Fast probe used by mutants.py. Exit 0 + "probe:green" when every check holds, else exit 1 + "probe:red"."""

import itertools
import json
import sys

import corpus
import fixtures as F
import licensor as L
import oracle as O

problems = []


def check(name, fn):
    try:
        if not fn():
            problems.append(name)
    except Exception as err:  # a mutant may raise; that counts as a kill, not a crash
        problems.append("%s raised %s" % (name, type(err).__name__))


def records_clean(res):
    code, out, err = res
    for text in (out, err):
        text.encode("ascii")
    return all(ln.count("\n") == 0 for ln in out.splitlines()) and err.count("\n") <= 1


def logic_ok(row):
    name, doc, verdict, labels, finds = row
    res = L.check_bytes(F.to_bytes(doc))
    lines = res[1].splitlines()
    if not records_clean(res) or "absent" in res[1] or res[1].count("\n") != 1 + len(labels) + len(finds):
        return False
    got = [tuple(ln.split(" ")) for ln in lines[1 + len(labels):]]
    labs = dict((ln.split(" ")[0], ln.split(" ")[1].split("=")[1]) for ln in lines[1:1 + len(labels)])
    return lines[0].split(" ")[0] == verdict and got == finds and labs == labels


for row in F.LOGIC:
    check("logic " + row[0], lambda row=row: logic_ok(row))
for name, raw, code in F.DENY:
    check("deny " + name, lambda raw=raw, code=code: L.check_bytes(raw)[:2] == (2, "")
          and L.check_bytes(raw)[2].startswith("DENY %s:" % code) and records_clean(L.check_bytes(raw)))
for name, raw, verdict in F.ACCEPTED:
    check("accept " + name, lambda raw=raw, verdict=verdict: L.check_bytes(raw)[1].startswith(verdict + " "))
check("argv missing", lambda: L.run([])[2].startswith("DENY missing_file:"))
check("unsupported not shown", lambda: "not shown" in L.check_bytes(F.to_bytes(F.LOGIC[3][1]))[1])
check("algebra 363", lambda: all(
    L.license_label(list(c)) == O.label_min(list(c))
    for k in range(1, 6) for c in itertools.product(L.STATUSES, repeat=k)))
check("tier match", lambda: L.check_bytes(F.to_bytes(
    F.statement([F.disc("e1", "III")], [F.con("c1", "show_trace", "II", ["reasoning_visibility"], ["e1"],
                                             "not_licensed")])))[1].splitlines()[1].startswith(
    "c1 computed=not_licensed"))
check("requires twice", lambda: L.check_bytes(F.DENY[-3][1])[2].startswith("DENY duplicate_requires:"))
rep = corpus.compare(corpus.build(size=400), L.check_bytes, O.judge)
check("corpus 400", lambda: rep["disagreements"] == 0)

if problems:
    sys.stdout.write("\n".join(problems[:5]) + "\nprobe:red\n")
    sys.exit(1)
sys.stdout.write("probe:green\n")
sys.exit(0)
