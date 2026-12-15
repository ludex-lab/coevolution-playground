"""Demo: every fixture through fairness.py, the fair case's deletion matrix, the cost counter and a few DENY
cases. Its stdout equals transcript.md. Offline, stdlib only, deterministic."""

import io
import json
import os
import sys

import fairness as F

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = ("fair_case", "contradiction_case", "ambiguous_case", "wrong_answer_case", "tell_case",
            "independent_slots_case", "two_clue_case", "channel_not_needed_case", "no_three_clue_path_case",
            "boundary_18_items_256_worlds")
DENY_SHOWN = ("bom_input__case", "duplicate_json_key__atom", "declared_in_case__channels", "bad_time__24_00",
              "bad_atom__mixed", "unknown_key__timed_atom", "too_many_items__19_items", "too_many_worlds__257_worlds")


def p(*parts):
    return os.path.join(HERE, *parts)


def cli(argv):
    out, err = io.StringIO(), io.StringIO()
    code = F.main(argv, out, err)
    return code, (out.getvalue() or err.getvalue()).strip()


def main(out=None):
    out = sys.stdout if out is None else out
    w = lambda line="": out.write(line + "\n")
    w("# w49-phone-trace-fairness demo (SYNTHETIC)")
    w()
    w("## 1. Every fixture: python3 -B fairness.py fixtures/<name>.json declared.json")
    w()
    w("| fixture | exit | stdout |")
    w("|---|---|---|")
    for name in FIXTURES:
        code, line = cli([p("fixtures", name + ".json"), p("declared.json")])
        w("| %s | %d | %s |" % (name, code, line))
    w()
    w("## 2. Fair case: delete each item in turn")
    w()
    case, declared = F.load(p("fixtures", "fair_case.json"), p("declared.json"))
    w("| deleted | channel | verdict | role |")
    w("|---|---|---|---|")
    for item in case["items"]:
        rest = dict(case, items=[x for x in case["items"] if x is not item])
        verdict = F.judge(rest, declared)[0]
        w("| %s | %s | %s | %s |" % (item["id"], item["channel"], verdict,
                                     "decoy" if verdict.startswith("FAIR") else "essential"))
    w()
    w("## 3. Cost counter (unit: world_eval_calls, one (subset, world) evaluation)")
    w()
    for name, n, worlds in (("fair_case", 9, 48), ("boundary_18_items_256_worlds", 18, 256)):
        c, d = F.load(p("fixtures", name + ".json"), p("declared.json"))
        F.STATS["world_eval_calls"] = 0
        F.judge(c, d)
        w("%s: world_eval_calls=%d bound w*(1+n+C(n,2)+3+C(n,3))=%d" % (name, F.STATS["world_eval_calls"], F.formula(n, worlds)))
    w()
    w("## 4. DENY examples (exit 2, empty stdout, one stderr line)")
    w()
    for name in DENY_SHOWN:
        d = p("fixtures", "deny", name)
        with open(os.path.join(d, "cmd.json"), encoding="utf-8") as fh:
            argv = [os.path.join(d, a) for a in json.load(fh)["argv"]]
        code, line = cli(argv)
        w("%s: exit=%d %s" % (name, code, line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
