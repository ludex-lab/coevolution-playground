"""Recall is not composition: score a synthetic fact handoff twice.

Three invented workers hand off fact cards (`cards/*.json`). A reader answers each task with the keys it cites and
one number (`reader_outputs.json`). The required keys, the composition operator (`sum`, `product`, `bridge`), the
unit and the tolerance of every task come only from `tasks.json`; a reader output that declares any of them is
refused with DENY task_file_mismatch.

Arm A (recall only) passes a task when every required key is cited.
Arm B (this check) also recomputes the answer from the cited cards and compares it within the declared tolerance.

Usage: python3 -B check.py TASKS CARDS_DIR READER [--arm A|B] [--expect EXPECTED]
Exit 0: every verdict OK (or, with --expect, every verdict equals the declared one). Exit 1: otherwise.
Exit 2: DENY, with empty stdout and exactly one stderr line `DENY <code>: <detail>`.
"""

import json
import os
import sys
import time
from decimal import Decimal

TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
MAX_BYTES = 65536
OPERATORS = ("sum", "product", "bridge")
LINK = "link"
FACTOR = "factor"
TASK_KEYS = ("id", "operator", "keys", "unit", "tolerance")
TOLERANCE_KEYS = ("amount", "unit")
READER_KEYS = ("task", "cited_keys", "answer")
SMUGGLED = ("keys", "required_keys", "operator", "unit", "tolerance")
CARD_KEYS = ("worker", "key", "value", "unit")
VERDICTS = ("OK", "ESCALATE recall_missing", "ESCALATE compose_wrong", "HOLD unit_mismatch")
DENY_CODES = ("missing_input", "bad_json", "oversized", "unknown_key", "missing_key", "bad_type", "bad_value",
              "task_file_mismatch", "unknown_card", "duplicate_id", "task_coverage", "bad_bridge", "timeout")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("bad_json", "duplicate object key %r" % key)
        out[key] = value
    return out


def _constant(name):
    raise Deny("bad_json", "non-finite number %s" % name)


def parse_json(raw, what):
    if len(raw) > MAX_BYTES:
        raise Deny("oversized", "%s is %d bytes, over %d" % (what, len(raw), MAX_BYTES))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % what)
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=Decimal, parse_constant=_constant)
    except ValueError as exc:
        raise Deny("bad_json", "%s: %s" % (what, str(exc).split(":")[0]))


def fields(obj, names, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s is not an object" % where)
    for key in obj:
        if key not in names:
            raise Deny("unknown_key", "%s has unknown key %r" % (where, key))
    for key in names:
        if key not in obj:
            raise Deny("missing_key", "%s lacks %r" % (where, key))


def text(value, where):
    if type(value) is not str or not value:
        raise Deny("bad_type", "%s is not a non-empty string" % where)
    return value


def number(value, where):
    if type(value) not in (int, Decimal):
        raise Deny("bad_type", "%s is not a number" % where)
    return value


def key_list(value, where):
    if type(value) is not list or not value:
        raise Deny("bad_type", "%s is not a non-empty list" % where)
    for item in value:
        text(item, where + " item")
    if len(set(value)) != len(value):
        raise Deny("bad_value", "%s repeats a key" % where)
    return list(value)


def synthetic(doc, names, what):
    fields(doc, names, what)
    if doc["synthetic"] is not True:
        raise Deny("bad_type", "%s synthetic must be true" % what)


def parse_tasks(raw):
    doc = parse_json(raw, "tasks")
    synthetic(doc, ("synthetic", "tasks"), "tasks")
    if type(doc["tasks"]) is not list or not doc["tasks"]:
        raise Deny("bad_type", "tasks.tasks is not a non-empty list")
    tasks = {}
    for i, item in enumerate(doc["tasks"]):
        where = "task %d" % i
        fields(item, TASK_KEYS, where)
        tid = text(item["id"], where + " id")
        if tid in tasks:
            raise Deny("duplicate_id", "task id %r appears twice" % tid)
        op = text(item["operator"], where + " operator")
        if op not in OPERATORS:
            raise Deny("bad_value", "%s operator %r is not one of %s" % (where, op, "/".join(OPERATORS)))
        keys = key_list(item["keys"], where + " keys")
        if len(keys) < 2:
            raise Deny("bad_value", "%s needs at least 2 keys" % where)
        unit = text(item["unit"], where + " unit")
        if unit in (LINK, FACTOR):
            raise Deny("bad_value", "%s unit %r cannot be a task unit" % (where, unit))
        fields(item["tolerance"], TOLERANCE_KEYS, where + " tolerance")
        amount = number(item["tolerance"]["amount"], where + " tolerance amount")
        if amount < 0:
            raise Deny("bad_value", "%s tolerance is negative" % where)
        if item["tolerance"]["unit"] != unit:
            raise Deny("bad_value", "%s tolerance unit differs from the task unit" % where)
        tasks[tid] = {"id": tid, "operator": op, "keys": keys, "unit": unit, "tolerance": amount}
    return tasks


def parse_cards(files):
    if not files:
        raise Deny("missing_input", "no cards/*.json file")
    deck = {}
    for name, raw in files:
        doc = parse_json(raw, name)
        synthetic(doc, ("synthetic", "cards"), name)
        if type(doc["cards"]) is not list or not doc["cards"]:
            raise Deny("bad_type", "%s cards is not a non-empty list" % name)
        stem = name[:-len(".json")]
        for i, card in enumerate(doc["cards"]):
            where = "%s card %d" % (name, i)
            fields(card, CARD_KEYS, where)
            if text(card["worker"], where + " worker") != stem:
                raise Deny("bad_value", "%s worker differs from its file name" % where)
            key = text(card["key"], where + " key")
            unit = text(card["unit"], where + " unit")
            if unit == LINK:
                text(card["value"], where + " link value")
            else:
                number(card["value"], where + " value")
            if key in deck:
                raise Deny("duplicate_id", "card key %r appears twice" % key)
            deck[key] = {"worker": card["worker"], "key": key, "value": card["value"], "unit": unit}
    return deck


def parse_outputs(raw, tasks, deck):
    doc = parse_json(raw, "reader_outputs")
    synthetic(doc, ("synthetic", "outputs"), "reader_outputs")
    if type(doc["outputs"]) is not list:
        raise Deny("bad_type", "reader_outputs.outputs is not a list")
    outputs = {}
    for i, item in enumerate(doc["outputs"]):
        where = "output %d" % i
        if type(item) is not dict:
            raise Deny("bad_type", "%s is not an object" % where)
        for key in item:
            if key in SMUGGLED:
                raise Deny("task_file_mismatch",
                           "%s declares %r; keys and operator come only from tasks.json" % (where, key))
        fields(item, READER_KEYS, where)
        tid = text(item["task"], where + " task")
        if tid not in tasks:
            raise Deny("task_coverage", "%s names unknown task %r" % (where, tid))
        if tid in outputs:
            raise Deny("task_coverage", "task %r has two outputs" % tid)
        cited = key_list(item["cited_keys"], where + " cited_keys")
        for key in cited:
            if key not in deck:
                raise Deny("unknown_card", "%s cites %r, which no card has" % (where, key))
        outputs[tid] = {"task": tid, "cited_keys": cited, "answer": number(item["answer"], where + " answer")}
    for tid in tasks:
        if tid not in outputs:
            raise Deny("task_coverage", "task %r has no output" % tid)
    return outputs


def link_tasks(tasks, deck):
    for tid, task in tasks.items():
        for key in task["keys"]:
            if key not in deck:
                raise Deny("unknown_card", "task %r needs %r, which no card has" % (tid, key))
        chain = [deck[k] for k in task["keys"]]
        if task["operator"] != "bridge":
            if any(c["unit"] == LINK for c in chain):
                raise Deny("bad_value", "task %r combines a link card arithmetically" % tid)
            continue
        for card, nxt in zip(chain, task["keys"][1:]):
            if card["unit"] != LINK or card["value"] != nxt:
                raise Deny("bad_bridge", "task %r: card %r does not link to %r" % (tid, card["key"], nxt))
        if chain[-1]["unit"] == LINK:
            raise Deny("bad_bridge", "task %r ends on a link card" % tid)


def arm_a(task, out, deck):
    missing = [k for k in task["keys"] if k not in out["cited_keys"]]
    if missing:
        return "ESCALATE recall_missing", "missing=" + ",".join(missing)
    return "OK", ""


def units_agree(task, cards):
    op = task["operator"]
    if op == "bridge":
        dims = [cards[-1]["unit"]] if cards else []
    elif op == "product":
        dims = [c["unit"] for c in cards if c["unit"] != FACTOR]
    else:
        dims = [c["unit"] for c in cards]
    detail = "units=%s task_unit=%s" % (",".join(c["unit"] for c in cards), task["unit"])
    if op == "product" and len(dims) != 1:
        return False, detail
    return all(u == task["unit"] for u in dims), detail


def recompute(task, deck, out):
    cited = {k: deck[k] for k in out["cited_keys"]}
    cards = [cited[k] for k in task["keys"] if k in cited]
    op = task["operator"]
    if op == "sum":
        total = 0
        for c in cards:
            total += c["value"]
        return total
    if op == "product":
        total = 1
        for c in cards:
            total *= c["value"]
        return total
    cur = cited[task["keys"][0]]
    while cur["unit"] == LINK:
        cur = cited[cur["value"]]
    return cur["value"]


def signed(value):
    return ("+" if value > 0 else "") + str(value)


def arm_b(task, out, deck):
    verdict = arm_a(task, out, deck)
    if verdict[0] != "OK":
        return verdict
    cited = {k: deck[k] for k in out["cited_keys"]}
    ok, detail = units_agree(task, [cited[k] for k in task["keys"] if k in cited])
    if not ok:
        return "HOLD unit_mismatch", detail
    expected = recompute(task, deck, out)
    diff = out["answer"] - expected
    if abs(diff) <= task["tolerance"]:
        return "OK", ""
    return "ESCALATE compose_wrong", "answer=%s expected=%s diff=%s %s" % (
        out["answer"], expected, signed(diff), task["unit"])


ARMS = {"A": arm_a, "B": arm_b}


def evaluate(tasks, deck, outputs, arm, deadline=None):
    fn = ARMS[arm]
    rows = []
    for tid, task in tasks.items():
        if deadline is not None and time.monotonic() > deadline:
            raise Deny("timeout", "past %d seconds; on_expiry DENY" % TIMEOUT["seconds"])
        verdict, detail = fn(task, outputs[tid], deck)
        rows.append((tid, verdict, detail))
    return rows


def parse_expected(raw, tasks, arm):
    doc = parse_json(raw, "expected")
    synthetic(doc, ("synthetic", "A", "B"), "expected")
    table = doc[arm]
    if type(table) is not dict:
        raise Deny("bad_type", "expected %s is not an object" % arm)
    if sorted(table) != sorted(tasks):
        raise Deny("task_coverage", "expected %s does not list exactly the tasks" % arm)
    for tid, verdict in table.items():
        if verdict not in VERDICTS:
            raise Deny("bad_value", "expected %s %r verdict %r is unknown" % (arm, tid, verdict))
    return table


def read(path, what):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        raise Deny("missing_input", "%s %s cannot be read" % (what, path))


def read_cards(path):
    if not os.path.isdir(path):
        raise Deny("missing_input", "cards directory %s does not exist" % path)
    names = sorted(n for n in os.listdir(path) if n.endswith(".json"))
    return [(n, read(os.path.join(path, n), "card file")) for n in names]


def load(tasks_path, cards_path, reader_path):
    tasks = parse_tasks(read(tasks_path, "tasks file"))
    deck = parse_cards(read_cards(cards_path))
    link_tasks(tasks, deck)
    outputs = parse_outputs(read(reader_path, "reader file"), tasks, deck)
    return tasks, deck, outputs


def parse_args(argv):
    pos, arm, expect = [], "B", None
    i = 0
    while i < len(argv):
        if argv[i] in ("--arm", "--expect"):
            if i + 1 >= len(argv):
                raise Deny("missing_input", "%s needs a value" % argv[i])
            if argv[i] == "--arm":
                arm = argv[i + 1]
            else:
                expect = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if len(pos) != 3:
        raise Deny("missing_input", "usage: check.py TASKS CARDS_DIR READER [--arm A|B] [--expect EXPECTED]")
    if arm not in ARMS:
        raise Deny("bad_value", "--arm must be A or B")
    return pos, arm, expect


def run(argv, deadline=None):
    if TIMEOUT["on_expiry"] != "DENY":
        raise Deny("bad_value", "TIMEOUT on_expiry must be DENY")
    if deadline is None:
        deadline = time.monotonic() + TIMEOUT["seconds"]
    pos, arm, expect = parse_args(argv)
    tasks, deck, outputs = load(*pos)
    table = parse_expected(read(expect, "expected file"), tasks, arm) if expect else None
    return run_loaded(tasks, deck, outputs, arm, table, deadline)


def run_loaded(tasks, deck, outputs, arm, table, deadline=None):
    rows = evaluate(tasks, deck, outputs, arm, deadline)
    lines = []
    for tid, verdict, detail in rows:
        lines.append(("task=%s arm=%s verdict=%s %s" % (tid, arm, verdict, detail)).rstrip())
    counts = [sum(1 for r in rows if r[1] == v) for v in VERDICTS]
    lines.append("summary arm=%s tasks=%d OK=%d recall_missing=%d compose_wrong=%d unit_mismatch=%d" % (
        (arm, len(rows)) + tuple(counts)))
    if table is None:
        return lines, 0 if counts[0] == len(rows) else 1
    diffs = [(tid, table[tid], verdict) for tid, verdict, _ in rows if table[tid] != verdict]
    for tid, declared, observed in diffs:
        lines.append("MISMATCH task=%s declared=%s observed=%s" % (tid, declared, observed))
    if diffs:
        lines.append("result=MISMATCH")
        return lines, 1
    lines.append("result=MATCH")
    return lines, 0


def main(argv=None, out=None, err=None):
    argv = sys.argv[1:] if argv is None else argv
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    try:
        lines, rc = run(argv)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    out.write("".join(line + "\n" for line in lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
