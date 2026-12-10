"""Seeded generator: vary the fixtures, not only the pinned set.

Builds N synthetic tasks (mixed sum / product / bridge) with their own cards from 3 invented workers and one reader
output each, serializes them to JSON text, and runs them through check.py's own parsers and both arms.
Reader outputs are of four planted kinds:
  clean          every required key cited; the answer is the recomputation moved by -tol, 0 or +tol
  plus_minus_one every key cited; the answer is off by exactly 1 whole unit (sign random)
  ten_pct        every key cited; the answer is off by 10% (rounded to the task's precision)
  wrong_bridge   bridge tasks only; every key cited plus a decoy card, and the answer is the decoy's value
  recall         one required key left uncited; the answer is correct
Prints the counts and ratios; the recorded output is robustness_output.txt.
"""

import json
import random
import sys
from decimal import ROUND_HALF_UP, Decimal

import check

SEED = 20261209
N = 300
WORKERS = ("amber", "birch", "cedar")
KIND_WEIGHTS = (("clean", 40), ("plus_minus_one", 20), ("ten_pct", 20), ("wrong_bridge", 10), ("recall", 10))
COMPOSE = ("plus_minus_one", "ten_pct", "wrong_bridge")


def pick_kind(rng, op):
    while True:
        roll = rng.randrange(100)
        for kind, weight in KIND_WEIGHTS:
            if roll < weight:
                break
            roll -= weight
        if kind != "wrong_bridge" or op == "bridge":
            return kind


def quantum(unit):
    return Decimal("0.001") if unit == "kg" else Decimal(1)


def quant(value, unit):
    q = Decimal(value).quantize(quantum(unit), rounding=ROUND_HALF_UP)
    return int(q) if unit != "kg" else q


def numeric(rng, unit):
    if unit == "kg":
        return Decimal(rng.randrange(500, 9000)) / 1000
    return rng.randrange(10, 400)


def make_task(rng, i):
    op = ("sum", "product", "bridge")[rng.randrange(3)]
    unit = ("credits", "parts", "kg")[rng.randrange(3)]
    tol = (Decimal("0.01"), Decimal("0.05"))[rng.randrange(2)] if unit == "kg" else rng.randrange(2)
    base = "g%03d" % i
    cards = []

    def add(key, value, card_unit):
        cards.append({"worker": WORKERS[rng.randrange(3)], "key": key, "value": value, "unit": card_unit})

    decoy = None
    if op == "sum":
        keys = ["%s.t%d" % (base, j) for j in range(rng.randrange(2, 5))]
        for k in keys:
            add(k, numeric(rng, unit), unit)
        expected = sum(c["value"] for c in cards)
    elif op == "product":
        keys = ["%s.base" % base, "%s.factor" % base]
        add(keys[0], numeric(rng, unit), unit)
        add(keys[1], rng.randrange(2, 10), "factor")
        expected = cards[0]["value"] * cards[1]["value"]
    else:
        hops = rng.randrange(1, 3)
        keys = ["%s.l%d" % (base, j) for j in range(hops)] + ["%s.end" % base]
        for k, nxt in zip(keys, keys[1:]):
            add(k, nxt, "link")
        add(keys[-1], numeric(rng, unit), unit)
        decoy = "%s.decoy" % base
        add(decoy, numeric(rng, unit), unit)
        expected = cards[-2]["value"]
    if rng.randrange(4) == 0:
        add("%s.spare" % base, numeric(rng, unit), unit)
    kind = pick_kind(rng, op)
    cited = list(keys)
    answer = expected
    if kind == "clean":
        answer = expected + (-tol, 0, tol)[rng.randrange(3)]
    elif kind == "plus_minus_one":
        answer = expected + (1 if rng.randrange(2) else -1)
    elif kind == "ten_pct":
        answer = quant(expected * (Decimal("1.1") if rng.randrange(2) else Decimal("0.9")), unit)
    elif kind == "wrong_bridge":
        cited.append(decoy)
        answer = [c["value"] for c in cards if c["key"] == decoy][0]
    else:
        cited.pop(rng.randrange(len(cited)))
    rng.shuffle(cited)
    task = {"id": base, "operator": op, "keys": keys, "unit": unit, "tolerance": {"amount": tol, "unit": unit}}
    out = {"task": base, "cited_keys": cited, "answer": answer}
    planted_diff = answer - expected
    return task, cards, out, kind, abs(planted_diff) <= tol


def to_json(obj):
    def enc(o):
        if isinstance(o, Decimal):
            return {"__decimal__": str(o)}
        raise TypeError(type(o))
    text = json.dumps(obj, default=enc, sort_keys=False)
    while '{"__decimal__": "' in text:
        start = text.index('{"__decimal__": "')
        end = text.index('"}', start)
        text = text[:start] + text[start + len('{"__decimal__": "'):end] + text[end + 2:]
    return text.encode("utf-8")


def generate(seed=SEED, n=N):
    rng = random.Random(seed)
    tasks, outs, meta = [], [], {}
    by_worker = {w: [] for w in WORKERS}
    for i in range(n):
        task, cards, out, kind, within = make_task(rng, i)
        tasks.append(task)
        outs.append(out)
        for c in cards:
            by_worker[c["worker"]].append(c)
        meta[task["id"]] = (kind, task["operator"], within)
    files = {
        "tasks": to_json({"synthetic": True, "tasks": tasks}),
        "cards": [(w + ".json", to_json({"synthetic": True, "cards": by_worker[w]})) for w in WORKERS],
        "reader": to_json({"synthetic": True, "outputs": outs}),
    }
    return files, meta


def run(files, chunk=100):
    """check.MAX_BYTES caps one file, so the generated set is checked in chunks of `chunk` tasks."""
    load = lambda raw: json.loads(raw.decode("utf-8"), parse_float=Decimal)
    tasks_all = load(files["tasks"])["tasks"]
    outs_all = load(files["reader"])["outputs"]
    cards_all = {}
    for name, raw in files["cards"]:
        for c in load(raw)["cards"]:
            cards_all[c["key"]] = (name, c)
    verdicts = {}
    for start in range(0, len(tasks_all), chunk):
        part = tasks_all[start:start + chunk]
        ids = {t["id"] for t in part}
        prefixes = tuple(i + "." for i in ids)
        cards = {}
        for key, (name, c) in cards_all.items():
            if key.startswith(prefixes):
                cards.setdefault(name, []).append(c)
        tasks = check.parse_tasks(to_json({"synthetic": True, "tasks": part}))
        deck = check.parse_cards([(n, to_json({"synthetic": True, "cards": cs})) for n, cs in sorted(cards.items())])
        check.link_tasks(tasks, deck)
        outs = check.parse_outputs(to_json({"synthetic": True, "outputs": [o for o in outs_all if o["task"] in ids]}),
                                   tasks, deck)
        for arm in ("A", "B"):
            for tid, verdict, _ in check.evaluate(tasks, deck, outs, arm):
                verdicts[(tid, arm)] = verdict
    return verdicts


def ratio(a, b):
    return "%d/%d (%.1f%%)" % (a, b, 100.0 * a / b) if b else "0/0 (n/a)"


def report(seed=SEED, n=N):
    files, meta = generate(seed, n)
    v = run(files)
    lines = ["robustness: seed=%d N=%d tasks (generator in robustness.py; check.py parsers and arms)" % (seed, n)]
    ops = {op: sum(1 for m in meta.values() if m[1] == op) for op in ("sum", "product", "bridge")}
    kinds = {k: sum(1 for m in meta.values() if m[0] == k) for k, _ in KIND_WEIGHTS}
    lines.append("operators: " + " ".join("%s=%d" % kv for kv in ops.items()))
    lines.append("kinds: " + " ".join("%s=%d" % kv for kv in kinds.items()))
    comp = [t for t, m in meta.items() if m[0] in COMPOSE]
    comp_out = [t for t in comp if not meta[t][2]]
    comp_in = [t for t in comp if meta[t][2]]
    clean = [t for t, m in meta.items() if m[0] == "clean"]
    recall = [t for t, m in meta.items() if m[0] == "recall"]
    flag = lambda t, arm: v[(t, arm)] != "OK"
    cw = lambda t, arm: v[(t, arm)] == "ESCALATE compose_wrong"
    lines.append("BEGIN_TABLE")
    lines.append("| measure | arm A (recall only) | arm B (recompute) |")
    lines.append("|---|---|---|")
    lines.append("| planted compose_wrong flagged (all %d planted) | %s | %s |" % (
        len(comp), ratio(sum(flag(t, "A") for t in comp), len(comp)), ratio(sum(cw(t, "B") for t in comp), len(comp))))
    lines.append("| planted compose_wrong flagged (%d outside the declared tolerance) | %s | %s |" % (
        len(comp_out), ratio(sum(flag(t, "A") for t in comp_out), len(comp_out)),
        ratio(sum(cw(t, "B") for t in comp_out), len(comp_out))))
    lines.append("| planted error within the declared tolerance (%d), flagged | %s | %s |" % (
        len(comp_in), ratio(sum(flag(t, "A") for t in comp_in), len(comp_in)),
        ratio(sum(cw(t, "B") for t in comp_in), len(comp_in))))
    lines.append("| false flags on clean tasks (%d) | %s | %s |" % (
        len(clean), ratio(sum(flag(t, "A") for t in clean), len(clean)), ratio(sum(flag(t, "B") for t in clean), len(clean))))
    lines.append("| recall_missing flagged (%d) | %s | %s |" % (
        len(recall), ratio(sum(v[(t, "A")] == "ESCALATE recall_missing" for t in recall), len(recall)),
        ratio(sum(v[(t, "B")] == "ESCALATE recall_missing" for t in recall), len(recall))))
    lines.append("END_TABLE")
    for k in COMPOSE:
        ts = [t for t in comp if meta[t][0] == k]
        lines.append("by kind %s: planted=%d within_tolerance=%d arm_B_flagged=%d arm_A_flagged=%d" % (
            k, len(ts), sum(meta[t][2] for t in ts), sum(cw(t, "B") for t in ts), sum(flag(t, "A") for t in ts)))
    for op in ("sum", "product", "bridge"):
        ts = [t for t in comp_out if meta[t][1] == op]
        lines.append("by operator %s: outside_tolerance=%d arm_B_flagged=%d" % (op, len(ts), sum(cw(t, "B") for t in ts)))
    lines.append("metric (arm B catches - arm A catches, planted compose_wrong): %d tasks" % (
        sum(cw(t, "B") for t in comp) - sum(flag(t, "A") for t in comp)))
    for other in range(seed + 1, seed + 5):
        f2, m2 = generate(other, n)
        v2 = run(f2)
        c2 = [t for t, m in m2.items() if m[0] in COMPOSE]
        o2 = [t for t in c2 if not m2[t][2]]
        k2 = [t for t, m in m2.items() if m[0] == "clean"]
        lines.append("other seed %d: arm B outside-tolerance recall %s; arm B clean false flags %s; arm A compose catches %s" % (
            other, ratio(sum(v2[(t, "B")] == "ESCALATE compose_wrong" for t in o2), len(o2)),
            ratio(sum(v2[(t, "B")] != "OK" for t in k2), len(k2)), ratio(sum(v2[(t, "A")] != "OK" for t in c2), len(c2))))
    sizes = [len(files["tasks"]), len(files["reader"])] + [len(raw) for _, raw in files["cards"]]
    lines.append("generated bytes: tasks=%d reader=%d cards=%s (checked in chunks of 100 tasks)" % (
        sizes[0], sizes[1], ",".join(str(s) for s in sizes[2:])))
    return lines


def main():
    sys.stdout.write("".join(line + "\n" for line in report()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
