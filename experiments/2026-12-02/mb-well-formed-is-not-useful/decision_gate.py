"""A well-formed probability is not a useful decision.

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network, no model. Reads an authored world of tasks (items with a gold label)
and runs (one named system answering every item of one task twice: once as
per-option yes/no questions, once as one multiple-choice question):

    {"tasks": [{"name": str, "options": [str, ...],
                "items": [{"id": str, "gold": option}, ...]}, ...],
     "runs":  [{"system": str, "run": str, "task": str,
                "uses": "boolean" | "choice",
                "boolean": {item: {option: p, ...}, ...},
                "choice":  {item: {option: p, ...}, ...}}, ...]}

Well-formed (strict, exact types; anything else is DENY):
    - every p is exactly an int or a float (bool, float and str subclasses,
      strings, null and any other object are DENY bad_type), finite
      (NaN, Infinity, 1e999 are DENY non_finite) and in [0, 1];
    - every answer names exactly the task's options, case-sensitive;
    - a Choice answer sums to 1 within CHOICE_SUM_TOL (math.fsum);
      a Boolean answer has no sum rule (each option is its own question).
    Types are checked before any comparison or lookup, so an object whose
    __eq__ or __lt__ raises is refused, never compared.

Decision: the option with the highest p; a tie goes to the first option in the
task's option order. Base-rate policy: always pick the task's majority gold
option; a tie goes to the first option in the task's option order.

    Arm A (form only)       PASS when every answer is well-formed and a
                            decision exists for every item. The loader DENYs
                            anything else, so on loaded input arm A is PASS.
    Arm B (decision)        scores the decisions of the question type the run
                            uses against the gold AND against the base-rate
                            policy, by error count on the task's items:
                            FAIL worse_than_base_rate     errors > base errors
                            FAIL no_better_than_base_rate errors == base errors
                                                          (tie rule: acting on
                                                          the model must beat
                                                          ignoring it)
                            FAIL type_reversal            another run with the
                                                          exact same system name
                                                          on the same task has
                                                          the other better type
                            PASS otherwise.
    The better type of a run is the question type with fewer errors; equal
    errors is "tie", and a tie is never a reversal.

The class of each run comes from the world alone, by its own code that counts
correct decisions (first match wins):

    below_base_rate > at_base_rate > type_reversal > beats_base_rate

Mode:
    python3 -B decision_gate.py --case DIR [--json]   world.json + declared.json + pins.txt

--case exits 0 only when the observed table equals declared.json row by row on
class, arm_a and arm_b over the union of run ids; otherwise 1. Malformed,
unreadable or unpinned input is on_expiry=DENY: exit 2, empty stdout, one
stderr line `DENY <code>: <detail>`. DENY is the only on_expiry value this gate
accepts.
"""

import hashlib
import json
import math
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 6
MAX_TASKS = 8
MAX_OPTIONS = 8
MAX_ITEMS = 64
MAX_RUNS = 64

# Declared tolerance for a Choice answer: |fsum(p) - 1| must be <= this.
CHOICE_SUM_TOL = 1e-06

PASS = "PASS"
FAIL = "FAIL"
VERDICTS = (PASS, FAIL)
BOOLEAN = "boolean"
CHOICE = "choice"
QTYPES = (BOOLEAN, CHOICE)
TIE = "tie"
CLASS_ORDER = ("below_base_rate", "at_base_rate", "type_reversal", "beats_base_rate")

# Tie rule: a decision exactly as good as the base rate does not beat it.
TIE_PASSES = False

WORLD_KEYS = ["runs", "tasks"]
TASK_KEYS = ["items", "name", "options"]
ITEM_KEYS = ["gold", "id"]
RUN_KEYS = ["boolean", "choice", "run", "system", "task", "uses"]
ROW_KEYS = ["arm_a", "arm_b", "class", "run"]
DECLARED_KEYS = ["rows"]

CASE_FILES = ("declared.json", "world.json")
PINS_FILE = "pins.txt"
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
SYSTEM_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
RUN_RE = re.compile(r"[a-z0-9][a-z0-9_]{0,15}")
TASK_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
OPTION_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,23}")
ITEM_RE = re.compile(r"[a-z0-9][a-z0-9_]{0,15}")


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ decisions

def decide(probs, options):
    """Highest p wins; a tie goes to the first option in the task's order."""
    best = options[0]
    for opt in options[1:]:
        if probs[opt] > probs[best]:
            best = opt
    return best


def base_rate_option(task):
    """Majority gold option; a tie goes to the first option in the task's order."""
    counts = {}
    for opt in task["options"]:
        counts[opt] = 0
    for _item, gold in task["items"]:
        counts[gold] += 1
    best = task["options"][0]
    for opt in task["options"][1:]:
        if counts[opt] > counts[best]:
            best = opt
    return best


def decisions(answers, task):
    return [decide(answers[item], task["options"]) for item, _gold in task["items"]]


def error_count(decided, task):
    return sum(1 for pick, (_item, gold) in zip(decided, task["items"]) if pick != gold)


def base_errors(task):
    base = base_rate_option(task)
    return error_count([base] * len(task["items"]), task)


def better_type(run, world):
    task = world["tasks"][run["task"]]
    eb = error_count(decisions(run[BOOLEAN], task), task)
    ec = error_count(decisions(run[CHOICE], task), task)
    if eb < ec:
        return BOOLEAN
    if ec < eb:
        return CHOICE
    return TIE


def in_reversal(run, world):
    """Another run, exact same system name, same task, with the other better type."""
    mine = better_type(run, world)
    if mine == TIE:
        return False
    for other in world["runs"]:
        if other["id"] == run["id"]:
            continue
        if other["system"] != run["system"]:
            continue
        if other["task"] != run["task"]:
            continue
        theirs = better_type(other, world)
        if theirs != TIE and theirs != mine:
            return True
    return False


# ------------------------------------------------------------------ the arms

def arm_a(run, world):
    """Form only. Everything it reads was checked by the loader, which DENYs."""
    return PASS, "well_formed"


def arm_b(run, world):
    """Decisions of the used type, scored against the gold and the base-rate policy."""
    task = world["tasks"][run["task"]]
    used_err = error_count(decisions(run[run["uses"]], task), task)
    base_err = base_errors(task)
    if used_err > base_err:
        return FAIL, "worse_than_base_rate"
    if used_err == base_err:
        if TIE_PASSES:
            return PASS, "tie_counted_as_pass"
        return FAIL, "no_better_than_base_rate"
    if in_reversal(run, world):
        return FAIL, "type_reversal"
    return PASS, "beats_base_rate"


# ------------------------------------------------------------------ the class

def hits(answers, task):
    """Correct decisions, counted on their own (not reused from the arms)."""
    n = 0
    for item, gold in task["items"]:
        if decide(answers[item], task["options"]) == gold:
            n += 1
    return n


def matched_classes(run, world):
    task = world["tasks"][run["task"]]
    base = base_rate_option(task)
    base_hits = sum(1 for _item, gold in task["items"] if gold == base)
    used_hits = hits(run[run["uses"]], task)
    found = set()
    if used_hits < base_hits:
        found.add("below_base_rate")
    if used_hits == base_hits:
        found.add("at_base_rate")

    def pref(r):
        own = world["tasks"][r["task"]]
        hb, hc = hits(r[BOOLEAN], own), hits(r[CHOICE], own)
        return BOOLEAN if hb > hc else (CHOICE if hc > hb else TIE)

    mine = pref(run)
    for other in world["runs"]:
        if other["id"] == run["id"] or other["system"] != run["system"] or other["task"] != run["task"]:
            continue
        theirs = pref(other)
        if mine != TIE and theirs != TIE and mine != theirs:
            found.add("type_reversal")
    if not found:
        found.add("beats_base_rate")
    return found


def classify(run, world):
    found = matched_classes(run, world)
    for cls in CLASS_ORDER:
        if cls in found:
            return cls
    raise Deny("internal", "no class matched")


def evaluate(world):
    rows = []
    for run in world["runs"]:
        task = world["tasks"][run["task"]]
        a, a_why = arm_a(run, world)
        b, b_why = arm_b(run, world)
        rows.append({
            "run": run["id"], "system": run["system"], "task": run["task"], "uses": run["uses"],
            "items": len(task["items"]),
            "errors_boolean": error_count(decisions(run[BOOLEAN], task), task),
            "errors_choice": error_count(decisions(run[CHOICE], task), task),
            "base_option": base_rate_option(task),
            "errors_base": base_errors(task),
            "better_type": better_type(run, world),
            "class": classify(run, world),
            "arm_a": a, "arm_a_reason": a_why,
            "arm_b": b, "arm_b_reason": b_why})
    return rows


# ------------------------------------------------------------------ strict form

def need_object(obj, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s is not an object" % where)


def need_list(obj, where):
    if type(obj) is not list:
        raise Deny("bad_type", "%s is not a list" % where)


def exact_keys(obj, keys, where):
    for k in obj:
        if type(k) is not str:
            raise Deny("bad_type", "%s has a key that is not a string" % where)
    if sorted(obj) != keys:
        raise Deny("bad_field", "%s must have exactly the fields %s" % (where, ",".join(keys)))


def need_name(value, pattern, where):
    """Exactly a str (no subclass), then the shape; never casefolded or trimmed."""
    if type(value) is not str:
        raise Deny("bad_type", "%s is not a string" % where)
    if pattern.fullmatch(value) is None:
        raise Deny("bad_id", "%s is not a valid name" % where)
    return value


def check_prob(value, where):
    """Exactly int or float, finite, in [0, 1]. Type first: nothing else is compared."""
    if type(value) is int:
        if value < 0 or value > 1:
            raise Deny("out_of_range", "%s is outside [0, 1]" % where)
        return float(value)
    if type(value) is not float:
        raise Deny("bad_type", "%s is not a number" % where)
    if not math.isfinite(value):
        raise Deny("non_finite", "%s is not finite" % where)
    if value < 0.0 or value > 1.0:
        raise Deny("out_of_range", "%s is outside [0, 1]" % where)
    return value


def check_answer(answer, options, qtype, where):
    """One typed answer: exactly the task's options, each a probability."""
    if type(answer) is not dict:
        raise Deny("bad_type", "%s is not an object" % where)
    keys = list(answer)
    for k in keys:
        if type(k) is not str:
            raise Deny("bad_type", "%s has an option key that is not a string" % where)
    if sorted(keys) != sorted(options):
        raise Deny("bad_options", "%s must name exactly the task's options" % where)
    probs = {}
    for opt in options:
        probs[opt] = check_prob(answer[opt], "%s option %s" % (where, opt))
    if qtype == CHOICE:
        total = math.fsum(probs[opt] for opt in options)
        if abs(total - 1.0) > CHOICE_SUM_TOL:
            raise Deny("choice_sum", "%s sums to %r, not 1 within %r" % (where, total, CHOICE_SUM_TOL))
    return probs


def parse_task(obj, where):
    need_object(obj, where)
    exact_keys(obj, TASK_KEYS, where)
    name = need_name(obj["name"], TASK_RE, "%s name" % where)
    opts = obj["options"]
    need_list(opts, "%s options" % where)
    if len(opts) < 2:
        raise Deny("bad_task", "%s needs at least 2 options" % where)
    if len(opts) > MAX_OPTIONS:
        raise Deny("too_many", "%s has more than %d options" % (where, MAX_OPTIONS))
    options = []
    for j, opt in enumerate(opts):
        opt = need_name(opt, OPTION_RE, "%s option %d" % (where, j))
        if opt in options:
            raise Deny("duplicate_id", "%s repeats option %s" % (where, opt))
        options.append(opt)
    items_in = obj["items"]
    need_list(items_in, "%s items" % where)
    if not items_in:
        raise Deny("bad_task", "%s has no items" % where)
    if len(items_in) > MAX_ITEMS:
        raise Deny("too_many", "%s has more than %d items" % (where, MAX_ITEMS))
    items = []
    seen = set()
    for j, item in enumerate(items_in):
        iwhere = "%s item %d" % (where, j)
        need_object(item, iwhere)
        exact_keys(item, ITEM_KEYS, iwhere)
        iid = need_name(item["id"], ITEM_RE, "%s id" % iwhere)
        if iid in seen:
            raise Deny("duplicate_id", "%s repeats item %s" % (iwhere, iid))
        seen.add(iid)
        gold = need_name(item["gold"], OPTION_RE, "%s gold" % iwhere)
        if gold not in options:
            raise Deny("unknown_option", "%s gold is not one of the task's options" % iwhere)
        items.append((iid, gold))
    return name, {"options": tuple(options), "items": tuple(items)}


def parse_answers(obj, task, qtype, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s is not an object" % where)
    for k in obj:
        if type(k) is not str:
            raise Deny("bad_type", "%s has an item key that is not a string" % where)
    want = [item for item, _gold in task["items"]]
    if sorted(obj) != sorted(want):
        raise Deny("bad_items", "%s must answer exactly the task's items" % where)
    return {item: check_answer(obj[item], task["options"], qtype, "%s item %s" % (where, item))
            for item in want}


def parse_world(obj):
    need_object(obj, "world.json")
    exact_keys(obj, WORLD_KEYS, "world.json")
    tasks_in = obj["tasks"]
    need_list(tasks_in, "tasks")
    if not tasks_in:
        raise Deny("bad_field", "tasks must be a non-empty list")
    if len(tasks_in) > MAX_TASKS:
        raise Deny("too_many", "more than %d tasks" % MAX_TASKS)
    tasks = {}
    for i, t in enumerate(tasks_in):
        name, task = parse_task(t, "task %d" % i)
        if name in tasks:
            raise Deny("duplicate_id", "task %d repeats a task name" % i)
        tasks[name] = task
    runs_in = obj["runs"]
    need_list(runs_in, "runs")
    if not runs_in:
        raise Deny("bad_field", "runs must be a non-empty list")
    if len(runs_in) > MAX_RUNS:
        raise Deny("too_many", "more than %d runs" % MAX_RUNS)
    runs = []
    ids = set()
    for i, r in enumerate(runs_in):
        where = "run %d" % i
        need_object(r, where)
        exact_keys(r, RUN_KEYS, where)
        system = need_name(r["system"], SYSTEM_RE, "%s system" % where)
        label = need_name(r["run"], RUN_RE, "%s run" % where)
        tname = need_name(r["task"], TASK_RE, "%s task" % where)
        if tname not in tasks:
            raise Deny("unknown_task", "%s names a task the world does not declare" % where)
        uses = r["uses"]
        if type(uses) is not str or uses not in QTYPES:
            raise Deny("bad_uses", "%s uses must be exactly boolean or choice" % where)
        rid = system + "/" + label
        if rid in ids:
            raise Deny("duplicate_id", "%s repeats run id %s" % (where, rid))
        ids.add(rid)
        task = tasks[tname]
        runs.append({"id": rid, "system": system, "run": label, "task": tname, "uses": uses,
                     BOOLEAN: parse_answers(r[BOOLEAN], task, BOOLEAN, "%s boolean" % where),
                     CHOICE: parse_answers(r[CHOICE], task, CHOICE, "%s choice" % where)})
    return {"tasks": tasks, "runs": runs}


def parse_declared(obj):
    need_object(obj, "declared.json")
    exact_keys(obj, DECLARED_KEYS, "declared.json")
    items = obj["rows"]
    need_list(items, "rows")
    if not items:
        raise Deny("bad_field", "rows must be a non-empty list")
    if len(items) > MAX_RUNS:
        raise Deny("too_many", "more than %d declared rows" % MAX_RUNS)
    table = {}
    for i, item in enumerate(items):
        where = "declared row %d" % i
        need_object(item, where)
        exact_keys(item, ROW_KEYS, where)
        rid = item["run"]
        if type(rid) is not str:
            raise Deny("bad_type", "%s run is not a string" % where)
        if rid in table:
            raise Deny("duplicate_id", "%s repeats a run" % where)
        cls, a, b = item["class"], item["arm_a"], item["arm_b"]
        if type(cls) is not str or cls not in CLASS_ORDER:
            raise Deny("bad_declared", "%s class is not a known class" % where)
        if type(a) is not str or a not in VERDICTS or type(b) is not str or b not in VERDICTS:
            raise Deny("bad_declared", "%s arm verdict is not PASS or FAIL" % where)
        table[rid] = (cls, a, b)
    return table


def json_depth(text):
    """Bracket depth outside strings, scanned iteratively; DENY past the cap."""
    depth = deepest = 0
    in_str = escaped = False
    for ch in text:
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise Deny("too_deep", "JSON nests deeper than %d" % MAX_JSON_DEPTH)
            deepest = max(deepest, depth)
        elif ch in "]}":
            depth -= 1
    return deepest


def _pairs_hook(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Deny("duplicate_key", "duplicate JSON key %r" % k[:48])
        out[k] = v
    return out


def _no_constant(name):
    raise Deny("non_finite", "JSON constant %s is not a finite number" % name)


def parse_json_bytes(data, name):
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_bom", "%s starts with a byte order mark" % name)
    if b"\r" in data:
        raise Deny("bad_cr", "%s contains a carriage return" % name)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_encoding", "%s is not UTF-8" % name)
    json_depth(text)
    try:
        return json.loads(text, object_pairs_hook=_pairs_hook, parse_constant=_no_constant)
    except json.JSONDecodeError as exc:
        raise Deny("bad_json", "%s line %d col %d" % (name, exc.lineno, exc.colno))


# ------------------------------------------------------------------ files and pins

def read_capped(path, name):
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_FILE_BYTES + 1)
    except FileNotFoundError:
        raise Deny("missing_file", "%s is missing" % name)
    except IsADirectoryError:
        raise Deny("unreadable", "%s is a folder" % name)
    except PermissionError:
        raise Deny("unreadable", "%s cannot be read" % name)
    if len(data) > MAX_FILE_BYTES:
        raise Deny("too_large", "%s is over %d bytes" % (name, MAX_FILE_BYTES))
    return data


def parse_pins(data, expected):
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise Deny("bad_pins", "pins.txt is not ASCII")
    if not text.endswith("\n"):
        raise Deny("bad_pins", "pins.txt must end with a newline")
    pins = {}
    for line in text[:-1].split("\n"):
        m = PIN_RE.fullmatch(line)
        if m is None:
            raise Deny("bad_pins", "pins.txt line is not `<sha256>  <size>  <name>`")
        sha, size, name = m.group(1), int(m.group(2)), m.group(3)
        if name not in expected:
            raise Deny("bad_pins", "pins.txt names an unexpected file")
        if name in pins:
            raise Deny("bad_pins", "pins.txt pins %s twice" % name)
        pins[name] = (sha, size)
    return pins


def load_dir(case_dir, files):
    if type(case_dir) is not str or not os.path.isdir(case_dir):
        raise Deny("missing_case", "case folder is missing")
    pins_path = os.path.join(case_dir, PINS_FILE)
    if not os.path.isfile(pins_path):
        raise Deny("unpinned", "no pins.txt beside the inputs")
    pins = parse_pins(read_capped(pins_path, PINS_FILE), files)
    blobs = {}
    for name in files:
        if name not in pins:
            raise Deny("unpinned", "%s has no pin" % name)
        data = read_capped(os.path.join(case_dir, name), name)
        sha, size = pins[name]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise Deny("pin_mismatch", "%s does not match its pin" % name)
        blobs[name] = data
    return blobs


# ------------------------------------------------------------------ the gate

def observed_table(rows):
    return {r["run"]: (r["class"], r["arm_a"], r["arm_b"]) for r in rows}


def verdict_counts(table):
    counts = {}
    for row in table.values():
        for cell in row:
            counts[cell] = counts.get(cell, 0) + 1
    return sorted(counts.items())


def compare_tables(observed, declared):
    """Row-by-row, three-column compare over the union of run ids."""
    diffs = []
    for key in sorted(set(declared) | set(observed)):
        if key not in observed:
            diffs.append("%s: declared but not observed" % key)
        elif key not in declared:
            diffs.append("%s: observed but not declared" % key)
        elif observed[key] != declared[key]:
            diffs.append("%s: observed %s, declared %s" % (key, "/".join(observed[key]), "/".join(declared[key])))
    return diffs


def summary(rows):
    out = {"runs": len(rows),
           "arm_a_pass": sum(1 for r in rows if r["arm_a"] == PASS),
           "arm_b_pass": sum(1 for r in rows if r["arm_b"] == PASS),
           "a_pass_b_fail": sorted(r["run"] for r in rows if r["arm_a"] == PASS and r["arm_b"] == FAIL)}
    for cls in CLASS_ORDER:
        out["class_" + cls] = sum(1 for r in rows if r["class"] == cls)
    return out


def render(rows, diffs, ok):
    s = summary(rows)
    out = ["# A well-formed probability is not a useful decision: verdicts", "",
           "| run | task | uses | n | err boolean | err choice | base | err base | better type | class | arm A | arm B | arm B reason |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %d | %d | %d | %s | %d | %s | %s | %s | %s | %s |" % (
            r["run"], r["task"], r["uses"], r["items"], r["errors_boolean"], r["errors_choice"],
            r["base_option"], r["errors_base"], r["better_type"], r["class"],
            r["arm_a"], r["arm_b"], r["arm_b_reason"]))
    out += ["",
            "- runs: %d" % s["runs"],
            "- arm A PASS: %d; arm B PASS: %d" % (s["arm_a_pass"], s["arm_b_pass"]),
            "- arm A PASS but arm B FAIL: %s" % (", ".join(s["a_pass_b_fail"]) or "none"),
            "- classes: %s" % ", ".join("%s %d" % (c, s["class_" + c]) for c in CLASS_ORDER),
            "- class order: %s" % " > ".join(CLASS_ORDER),
            "- choice sum tolerance: %r; tie rule: equal to base rate is %s" % (
                CHOICE_SUM_TOL, PASS if TIE_PASSES else FAIL),
            "- compare: row by row on class, arm_a and arm_b"]
    for d in diffs:
        out.append("- differs: %s" % d)
    out.append("- gate: %s" % ("PASS" if ok else "FAIL"))
    return "\n".join(out) + "\n"


def run(argv):
    if TIMEOUT["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("bad_config", "on_expiry must be DENY")
    as_json = False
    args = list(argv)
    if args and args[-1] == "--json":
        as_json = True
        args = args[:-1]
    if len(args) != 2 or args[0] != "--case":
        raise Deny("usage", "python3 -B decision_gate.py --case DIR [--json]")
    blobs = load_dir(args[1], CASE_FILES)
    world = parse_world(parse_json_bytes(blobs["world.json"], "world.json"))
    declared = parse_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    rows = evaluate(world)
    diffs = compare_tables(observed_table(rows), declared)
    ok = not diffs
    if as_json:
        text = json.dumps({"rows": rows, "summary": summary(rows), "differs": diffs,
                           "gate": "PASS" if ok else "FAIL", "timeout": TIMEOUT,
                           "choice_sum_tolerance": CHOICE_SUM_TOL},
                          sort_keys=True, indent=1) + "\n"
    else:
        text = render(rows, diffs, ok)
    return text, (0 if ok else 1)


def main(argv=None):
    try:
        text, rc = run(sys.argv[1:] if argv is None else argv)
    except Deny as exc:
        detail = " ".join(str(exc.detail).split()) or "refused"
        sys.stderr.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    sys.stdout.write(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
