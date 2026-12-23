"""Pinned verification script.

Usage: python3 -I -B check.py
- Verifies the SHA-256 of the pinned files against PINS (the same values as in PREREG.md).
- Verifies that PREREG.md lists each pinned digest.
- Verifies generator determinism, strata sizes and the flag pattern on a fixed non-run seed.
- If results.json exists, recomputes the run and compares it with results.json and results.out.
Exit code 0 when every verification holds, 1 otherwise.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import hashlib
import json

PINS = {
    "gen_records.py": "acb2d7b62de1396c546fe0cb66e713ec17e3a8363e51088dfa87bbd9a0e4e93c",
    "handlers.py": "e8525c3b9ec1eb3f4887d4518ad025f4d56b17ab8a9b70e0cad23e013e72be88",
    "evaluate.py": "3243bee23ffd7bd1a2b16b2ff644157e870fdef8aa0174a6f04e21aaef726743",
    "audit_prerun.py": "5ea510c40f5089ba559c58fa09950ee50935a7122b8f767e30bda36eaea4a0f2",
    "run_experiment.py": "f044c1709d3ff1b2fb82f3fc9bfb66086fd012ad665379eda2d9be92ccf92b41",
    "commit_order_check.py": "9178e924832c9582d3d14869c585d60a260e8bd64cf4ce16d32e5306c5014d74",
    "tests/__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "tests/test_check_abstain.py": "8ac3ca0398b3cbc40cc5b0f95bef4813a1df32b5c8e6f21504f77b3d3a47b698",
}

SELF_TEST_SEED = 7


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    problems = []
    for name, want in sorted(PINS.items()):
        got = sha256_file(HERE / name)
        if got != want:
            problems.append("hash mismatch: %s" % name)
        else:
            print("hash ok: %s" % name)

    prereg = HERE / "PREREG.md"
    if prereg.exists():
        text = prereg.read_text(encoding="utf-8")
        for name, want in sorted(PINS.items()):
            if want not in text:
                problems.append("PREREG.md does not list pinned hash of %s" % name)
        print("PREREG.md pin listing checked")
    else:
        problems.append("PREREG.md missing")

    import gen_records as g
    from evaluate import hypotheses, metrics
    a = g.generate(SELF_TEST_SEED)
    b = g.generate(SELF_TEST_SEED)
    if a != b:
        problems.append("generator is not deterministic")
    for s in g.STRATA:
        if sum(1 for r in a if r["stratum"] == s) != g.N_PER_STRATUM:
            problems.append("unexpected stratum size: %s" % s)
    for r in a:
        flagged = not g.identity_ok(r["extracted"])
        want_flag = r["stratum"] in ("source_inconsistent", "extraction_error")
        if flagged != want_flag:
            problems.append("unexpected flag pattern in stratum %s" % r["stratum"])
            break
        if not g.identity_ok(r["source_truth"]):
            problems.append("source_truth violates identity")
            break
    hypotheses(metrics(a))
    print("self-test ok on seed %d" % SELF_TEST_SEED)

    rj = HERE / "results.json"
    if rj.exists():
        import run_experiment
        res = run_experiment.compute()
        stored = json.loads(rj.read_text(encoding="utf-8"))
        if stored != json.loads(json.dumps(res, sort_keys=True)):
            problems.append("results.json differs from recomputation")
        else:
            print("results.json matches recomputation")
        ro = HERE / "results.out"
        if ro.exists():
            if ro.read_text(encoding="utf-8") != run_experiment.render(res):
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
