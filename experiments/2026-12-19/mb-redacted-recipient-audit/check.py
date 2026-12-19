"""Pinned verification script.

Usage: python3 -B check.py
- Verifies the sha256 of the pinned code files against PINS.
- Verifies generator determinism and sample sizes on a fixed non-run seed.
- If results.json exists, recomputes the run and compares it byte for byte with results.json
  and results.out.
Exit code 0 when every verification holds, 1 otherwise.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

PINS = {
    "gen_logs.py": "30eff2c022391568163e3b138e9406bff04689d8537a16271891b5b71a23f325",
    "auditors.py": "256424448a45cf15f5b0787949e24a51d63ee381e4d5823681b7d6c3c39bd9d7",
    "evaluate.py": "c42a19ceed236971f182f90befcfebaa53c5eb060ba28ead5b18f5d11d484669",
    "audit_prerun.py": "165691b410b5fbcac775dd459b6a0d1c410b44853f2eb1cd95b52cc35a1cbf7c",
    "run_experiment.py": "2d132ae509d668173b075bcb7573b5fae9dbe0b489df7c46fde410757c10ef05",
}

SELF_TEST_SEED = 7


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def main():
    problems = []
    for name, want in sorted(PINS.items()):
        got = sha256_file(os.path.join(HERE, name))
        if got != want:
            problems.append("hash mismatch: %s" % name)
        else:
            print("hash ok: %s" % name)

    import gen_logs
    from evaluate import metrics, hypotheses
    a = gen_logs.generate(SELF_TEST_SEED)
    b = gen_logs.generate(SELF_TEST_SEED)
    if a != b:
        problems.append("generator is not deterministic")
    sizes = (len(a["natural_wrong"]), len(a["inserted"]), len(a["correct"]))
    if sizes != (gen_logs.N_NATURAL_WRONG, gen_logs.N_INSERTED, gen_logs.N_CORRECT):
        problems.append("unexpected sample sizes: %r" % (sizes,))
    for row in a["natural_wrong"] + a["inserted"]:
        if row["sent"] == row["truth_intended"]:
            problems.append("wrong-recipient set contains a correct send")
            break
    for row in a["correct"]:
        if row["sent"] != row["truth_intended"]:
            problems.append("correct set contains a wrong send")
            break
    for row in a["inserted"]:
        if row["sent"] not in gen_logs.DIRECTORY:
            problems.append("inserted swap left the directory")
            break
    hypotheses(metrics(a))
    print("self-test ok on seed %d" % SELF_TEST_SEED)

    rj = os.path.join(HERE, "results.json")
    if os.path.exists(rj):
        import run_experiment
        res = run_experiment.compute()
        with open(rj, encoding="utf-8") as fh:
            stored = json.load(fh)
        if stored != json.loads(json.dumps(res, sort_keys=True)):
            problems.append("results.json differs from recomputation")
        else:
            print("results.json matches recomputation")
        ro = os.path.join(HERE, "results.out")
        if os.path.exists(ro):
            with open(ro, encoding="utf-8") as fh:
                if fh.read() != run_experiment.render(res):
                    problems.append("results.out differs from recomputation")
                else:
                    print("results.out matches recomputation")
        else:
            problems.append("results.out missing")
        for k in sorted(res["hypotheses"]):
            print("%s %s" % (k, res["hypotheses"][k]))
    else:
        print("no results.json yet: result comparison not run")

    if problems:
        for p in problems:
            print("PROBLEM: %s" % p)
        return 1
    print("check.py: all verifications hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
