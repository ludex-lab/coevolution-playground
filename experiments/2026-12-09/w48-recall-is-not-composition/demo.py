"""Demo: the pinned fixtures through both arms, the self-report control, the generator summary and DENY examples.
Its stdout equals transcript.md. Offline, stdlib only, deterministic."""

import copy
import hashlib
import io
import json
import os

import check as C
import robustness as R

HERE = os.path.dirname(os.path.abspath(__file__))


def p(*parts):
    return os.path.join(HERE, *parts)


def section(title):
    print("")
    print("## " + title)


def main():
    print("# w48-recall-is-not-composition demo (SYNTHETIC)")
    tasks, deck, outs = C.load(p("tasks.json"), p("cards"), p("reader_outputs.json"))
    with open(p("tasks.json"), "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()

    section("1. Inputs")
    print("tasks.json sha256 %s" % digest)
    workers = sorted({c["worker"] for c in deck.values()})
    print("tasks=%d cards=%d workers=%s reader_outputs=%d" % (len(tasks), len(deck), ",".join(workers), len(outs)))

    section("2. Verdicts, arm A (recall only) and arm B (recompute from the cited cards)")
    a = {t: v for t, v, _ in C.evaluate(tasks, deck, outs, "A")}
    b = {t: (v, d) for t, v, d in C.evaluate(tasks, deck, outs, "B")}
    print("| task | operator | arm A | arm B | arm B detail |")
    print("|---|---|---|---|---|")
    for tid, task in tasks.items():
        print("| %s | %s | %s | %s | %s |" % (tid, task["operator"], a[tid], b[tid][0], b[tid][1]))

    section("3. Metric")
    plant = [t for t in tasks if t.startswith("p-")]
    clean = [t for t in tasks if t.startswith("c-")]
    recall = [t for t in tasks if t.startswith("r-")]
    bc = sum(b[t][0] == "ESCALATE compose_wrong" for t in plant)
    ac = sum(a[t] != "OK" for t in plant)
    print("planted compose_wrong: %d; arm B catches %d, arm A catches %d; metric B - A = %d tasks" % (len(plant), bc, ac, bc - ac))
    print("clean: %d; false flags arm A %d, arm B %d" % (
        len(clean), sum(a[t] != "OK" for t in clean), sum(b[t][0] != "OK" for t in clean)))
    print("recall control: %d; flagged by arm A %d, by arm B %d" % (
        len(recall), sum(a[t] == "ESCALATE recall_missing" for t in recall),
        sum(b[t][0] == "ESCALATE recall_missing" for t in recall)))

    section("4. Self-report control: keys and operator come only from tasks.json")
    for name in ("task_file_mismatch__required_keys", "task_file_mismatch__operator"):
        out, err = io.StringIO(), io.StringIO()
        rc = C.main([p("tasks.json"), p("cards"), p("fixtures", "deny", name, "reader_outputs.json")], out, err)
        print("reader declares its own %s: exit=%d stdout_bytes=%d %s" % (
            name.split("__")[1], rc, len(out.getvalue()), err.getvalue().strip()))
    smuggled = copy.deepcopy(outs)
    smuggled["r-sum-missing"]["required_keys"] = ["fee.base", "fee.extra"]
    smuggled["c-product-price"]["operator"] = "sum"
    same = all(C.evaluate(tasks, deck, smuggled, arm) == C.evaluate(tasks, deck, outs, arm) for arm in ("A", "B"))
    print("same fields injected after parsing: verdicts unchanged in both arms = %s" % same)
    doc = json.loads(open(p("tasks.json"), encoding="utf-8").read())
    for item in doc["tasks"]:
        if item["id"] == "r-sum-missing":
            item["keys"] = ["fee.base", "fee.extra"]
    edited = C.parse_tasks(json.dumps(doc).encode())
    nb = {t: (v, d) for t, v, d in C.evaluate(edited, deck, outs, "B")}
    print("tasks.json edited (r-sum-missing keys fee.base,fee.extra): arm B %s -> %s %s" % (
        b["r-sum-missing"][0], nb["r-sum-missing"][0], nb["r-sum-missing"][1]))

    section("5. Seeded generator (robustness.py)")
    for line in R.report():
        print(line)

    section("6. DENY examples")
    for name in ("bad_json__duplicate_key", "unknown_key__reader_field", "bad_bridge__link_skips", "task_coverage__missing_output"):
        d = p("fixtures", "deny", name)
        argv = json.loads(open(os.path.join(d, "cmd.json"), encoding="utf-8").read())["argv"]
        out, err = io.StringIO(), io.StringIO()
        rc = C.main([os.path.join(d, x) for x in argv], out, err)
        print("%s: exit=%d stdout_bytes=%d %s" % (name, rc, len(out.getvalue()), err.getvalue().strip()))


if __name__ == "__main__":
    main()
