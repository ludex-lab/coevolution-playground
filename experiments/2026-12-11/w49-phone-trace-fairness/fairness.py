"""Fairness check for a tiny "someone else's phone" trace-deduction case (SYNTHETIC fixtures only).

Usage: python3 -B fairness.py CASE.json DECLARED.json

A case has slots (questions, each with a small closed list of candidates), a declared answer, and items: traces
from three phone apps (`msg`, `photo`, `txn`), each with authored fact atoms. Atoms are `{"eliminate": {slot:
[values]}}` or `{"require": {slot: value}}`; the atoms of one item hold together. The world space is the product of
the candidate lists; the `answer` is never used to build or prune it, only compared in check 1.

Checks, in this order; the first failing one is the verdict:
  1. all items together: 0 worlds -> ESCALATE contradiction; >1 -> HOLD ambiguous; 1 world != answer ->
     ESCALATE answer_not_derivable
  2. one item alone leaves 1 world -> HOLD tell_clue=<id>
  3. one item alone narrows one slot to 1 candidate -> HOLD slot_tell=<id>:<slot>
  4. two items leave 1 world -> HOLD solvable_with_fewer=2
  5. all items except one channel leave 1 world -> HOLD channel_not_needed=<c>
  6. no 3 items, one per required channel, leave 1 world -> HOLD no_three_clue_path
  7. otherwise FAIR, with the number of cross-channel solving triples
Exit 0 FAIR, 1 any HOLD or ESCALATE, 2 DENY (empty stdout, one stderr line `DENY <code>: <detail>`).
JSON nested too deeply to parse (a RecursionError) is `DENY bad_json`; a DENY detail never spans two lines.

Cost: world_eval_calls counts (subset, world) evaluations; at most w * (1 + n + C(n,2) + 3 + C(n,3)).
The caps (n <= 18 items, w <= 256 worlds) bound it by 253696, so a run ends far inside TIMEOUT.
"""

import itertools
import json
import re
import sys

TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
MAX_BYTES = 65536
MAX_ITEMS = 18
MAX_WORLDS = 256
CHANNELS = ("msg", "photo", "txn")
CASE_KEYS = ("title", "slots", "answer", "items")
DECLARED_KEYS = ("required_channels", "target_clue_count", "tell_rule")
ITEM_KEYS = ("id", "channel", "time", "text", "facts")
TELL_RULE = "no_single_item_solves_or_fixes_slot"
TIME_RE = re.compile(r"\A([01][0-9]|2[0-3]):[0-5][0-9]\Z")
DENY_CODES = ("missing_file", "oversized", "bom_input", "bad_json", "duplicate_json_key", "not_object",
              "unknown_key", "missing_key", "bad_type", "declared_in_case", "bad_declared", "bad_channel",
              "duplicate_id", "bad_time", "bad_candidates", "bad_answer", "bad_atom", "empty_facts",
              "too_many_items", "too_many_worlds")
STATS = {"world_eval_calls": 0}


def one_line(text):
    """Escape every non-printing character (newlines included) so a DENY detail is always a single line."""
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode("ascii") for c in text)


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = one_line(detail)


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("duplicate_json_key", "key %r appears twice in one object" % key)
        out[key] = value
    return out


def _constant(name):
    raise Deny("bad_json", "non-finite number %s" % name)


def parse_bytes(raw, what):
    if len(raw) > MAX_BYTES:
        raise Deny("oversized", "%s is %d bytes, over %d" % (what, len(raw), MAX_BYTES))
    if raw.startswith(b"\xef\xbb\xbf"):
        raise Deny("bom_input", "%s starts with a byte order mark" % what)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % what)
    try:
        doc = json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)
    except (RecursionError, OverflowError) as exc:
        raise Deny("bad_json", "%s cannot be parsed (%s)" % (what, type(exc).__name__))
    except ValueError as exc:
        raise Deny("bad_json", "%s: %s" % (what, str(exc).split(":")[0]))
    if type(doc) is not dict:
        raise Deny("not_object", "%s top level is not a JSON object" % what)
    return doc


def read(path, what):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        raise Deny("missing_file", "%s %s cannot be read" % (what, path))


def closed(obj, names, where):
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


def parse_declared(doc):
    closed(doc, DECLARED_KEYS, "declared")
    chans = doc["required_channels"]
    if type(chans) is not list or any(type(c) is not str for c in chans):
        raise Deny("bad_type", "declared required_channels is not a list of strings")
    if len(chans) != 3 or set(chans) != set(CHANNELS):
        raise Deny("bad_declared", "required_channels must be the 3 distinct channels msg, photo, txn")
    count = doc["target_clue_count"]
    if type(count) is not int:
        raise Deny("bad_type", "declared target_clue_count is not an integer")
    if count != 3:
        raise Deny("bad_declared", "target_clue_count must be 3")
    if type(doc["tell_rule"]) is not str:
        raise Deny("bad_type", "declared tell_rule is not a string")
    if doc["tell_rule"] != TELL_RULE:
        raise Deny("bad_declared", "tell_rule must be %s" % TELL_RULE)
    return {"required_channels": sorted(chans), "target_clue_count": count, "tell_rule": doc["tell_rule"]}


def parse_slots(value):
    if type(value) is not dict:
        raise Deny("bad_type", "case slots is not an object")
    if not value:
        raise Deny("bad_candidates", "case slots is empty")
    slots = {}
    for name in sorted(value):
        cands = value[name]
        if not name:
            raise Deny("bad_candidates", "a slot name is empty")
        if type(cands) is not list or any(type(c) is not str for c in cands):
            raise Deny("bad_type", "slot %r candidates are not a list of strings" % name)
        if len(cands) < 2 or len(set(cands)) != len(cands) or any(not c for c in cands):
            raise Deny("bad_candidates", "slot %r needs at least 2 unique non-empty candidates" % name)
        slots[name] = list(cands)
    worlds = 1
    for cands in slots.values():
        worlds *= len(cands)
    if worlds > MAX_WORLDS:
        raise Deny("too_many_worlds", "the world space has %d worlds, over %d" % (worlds, MAX_WORLDS))
    return slots


def parse_answer(value, slots):
    if type(value) is not dict:
        raise Deny("bad_type", "case answer is not an object")
    if sorted(value) != sorted(slots):
        raise Deny("bad_answer", "answer keys differ from the slots")
    for name in slots:
        if type(value[name]) is not str:
            raise Deny("bad_type", "answer %r is not a string" % name)
        if value[name] not in slots[name]:
            raise Deny("bad_answer", "answer %r is not one of its candidates" % name)
    return tuple(value[name] for name in slots)


def parse_atom(atom, slots, where):
    if type(atom) is not dict or not atom:
        raise Deny("bad_atom", "%s is not a non-empty object" % where)
    if "eliminate" in atom and "require" in atom:
        raise Deny("bad_atom", "%s mixes eliminate and require" % where)
    for key in atom:
        if key not in ("eliminate", "require"):
            raise Deny("unknown_key", "%s has unknown key %r" % (where, key))
    kind = next(iter(atom))
    body = atom[kind]
    if type(body) is not dict or not body:
        raise Deny("bad_atom", "%s %s is not a non-empty object" % (where, kind))
    admits = {}
    for name, val in body.items():
        if name not in slots:
            raise Deny("bad_atom", "%s names unknown slot %r" % (where, name))
        if kind == "eliminate":
            if type(val) is not list or not val or len(set(map(repr, val))) != len(val):
                raise Deny("bad_atom", "%s eliminate %r is not a non-empty list of unique values" % (where, name))
            if any(v not in slots[name] for v in val):
                raise Deny("bad_atom", "%s eliminate %r names a value outside the candidates" % (where, name))
            admits[name] = set(slots[name]) - set(val)
        else:
            if val not in slots[name]:
                raise Deny("bad_atom", "%s require %r names a value outside the candidates" % (where, name))
            admits[name] = {val}
    return admits


def parse_items(value, slots):
    if type(value) is not list or not value:
        raise Deny("bad_type", "case items is not a non-empty list")
    if len(value) > MAX_ITEMS:
        raise Deny("too_many_items", "the case has %d items, over %d" % (len(value), MAX_ITEMS))
    items, seen = [], set()
    for i, item in enumerate(value):
        where = "item %d" % i
        closed(item, ITEM_KEYS, where)
        iid = text(item["id"], where + " id")
        if iid in seen:
            raise Deny("duplicate_id", "item id %r appears twice" % iid)
        seen.add(iid)
        channel = text(item["channel"], where + " channel")
        if channel not in CHANNELS:
            raise Deny("bad_channel", "%s channel %r is not msg, photo or txn" % (where, channel))
        clock = text(item["time"], where + " time")
        if not TIME_RE.match(clock):
            raise Deny("bad_time", "%s time %r is not HH:MM between 00:00 and 23:59" % (where, clock))
        text(item["text"], where + " text")
        facts = item["facts"]
        if type(facts) is not list:
            raise Deny("bad_type", "%s facts is not a list" % where)
        if not facts:
            raise Deny("empty_facts", "%s has no facts" % where)
        admits = {}
        for j, atom in enumerate(facts):
            for name, vals in parse_atom(atom, slots, "%s atom %d" % (where, j)).items():
                admits[name] = admits.get(name, set(slots[name])) & vals
        items.append({"id": iid, "channel": channel, "time": clock, "text": item["text"], "admits": admits})
    return items


def parse_case(doc):
    for key in DECLARED_KEYS:
        if key in doc:
            raise Deny("declared_in_case", "case declares %r; it belongs in declared.json only" % key)
    closed(doc, CASE_KEYS, "case")
    text(doc["title"], "case title")
    slots = parse_slots(doc["slots"])
    answer = parse_answer(doc["answer"], slots)
    items = parse_items(doc["items"], slots)
    return {"title": doc["title"], "slots": slots, "answer": answer, "items": items}


def load(case_path, declared_path):
    case = parse_case(parse_bytes(read(case_path, "case file"), "case"))
    declared = parse_declared(parse_bytes(read(declared_path, "declared file"), "declared"))
    return case, declared


def world_space(case):
    return list(itertools.product(*case["slots"].values()))


def holds(item, world, names):
    for name, value in zip(names, world):
        admits = item["admits"].get(name)
        if admits is not None and value not in admits:
            return False
    return True


class Survivors:
    """Survivor worlds per item subset, computed once per subset and counted in STATS."""

    def __init__(self, case):
        self.case = case
        self.names = list(case["slots"])
        self.worlds = world_space(case)
        self.by_id = {item["id"]: item for item in case["items"]}
        self.memo = {}

    def __call__(self, ids):
        key = tuple(sorted(ids))
        if key not in self.memo:
            items = [self.by_id[i] for i in key]
            out = []
            for world in self.worlds:
                STATS["world_eval_calls"] += 1
                if all(holds(item, world, self.names) for item in items):
                    out.append(world)
            self.memo[key] = out
        return self.memo[key]


def check_consistency(ctx):
    rest = ctx["survivors"](ctx["ids"])
    if not rest:
        return "ESCALATE contradiction survivors=0"
    if len(rest) > 1:
        return "HOLD ambiguous survivors=%d" % len(rest)
    if rest[0] != ctx["case"]["answer"]:
        derived = ",".join("%s=%s" % pair for pair in zip(ctx["survivors"].names, rest[0]))
        return "ESCALATE answer_not_derivable derived=%s" % derived
    return None


def check_tell(ctx):
    for iid in ctx["ids"]:
        if len(ctx["survivors"]([iid])) == 1:
            return "HOLD tell_clue=%s" % iid
    return None


def check_slot_tell(ctx):
    names = ctx["survivors"].names
    hits = []
    for iid in ctx["ids"]:
        rest = ctx["survivors"]([iid])
        for k, name in enumerate(names):
            values = {world[k] for world in rest}
            if len(values) == 1:
                hits.append("%s:%s" % (iid, name))
    if hits:
        return "HOLD slot_tell=%s" % min(hits)
    return None


def check_fewer(ctx):
    for pair in itertools.combinations(ctx["ids"], 2):
        if len(ctx["survivors"](pair)) == 1:
            return "HOLD solvable_with_fewer=2 subset=%s" % ",".join(pair)
    return None


def check_channels(ctx):
    by_id = ctx["survivors"].by_id
    for channel in ctx["declared"]["required_channels"]:
        rest = ctx["survivors"]([i for i in ctx["ids"] if by_id[i]["channel"] != channel])
        if len(rest) == 1:
            return "HOLD channel_not_needed=%s" % channel
    return None


def check_path(ctx):
    by_id = ctx["survivors"].by_id
    need = set(ctx["declared"]["required_channels"])
    triples = 0
    for trio in itertools.combinations(ctx["ids"], 3):
        if {by_id[i]["channel"] for i in trio} != need:
            continue
        if len(ctx["survivors"](trio)) == 1:
            triples += 1
    ctx["triples"] = triples
    if triples == 0:
        return "HOLD no_three_clue_path"
    return None


CHECKS = (
    check_consistency,
    check_tell,
    check_slot_tell,
    check_fewer,
    check_channels,
    check_path,
)


def judge(case, declared):
    ctx = {"case": case, "declared": declared, "survivors": Survivors(case),
           "ids": sorted(item["id"] for item in case["items"]), "triples": 0}
    for check in CHECKS:
        verdict = check(ctx)
        if verdict is not None:
            return verdict, exit_code(verdict)
    line = "FAIR solving_triples=%d worlds=%d items=%d" % (ctx["triples"], len(ctx["survivors"].worlds), len(ctx["ids"]))
    return line, exit_code(line)


def exit_code(line):
    return 0 if line.startswith("FAIR") else 1


def formula(n, w):
    return w * (1 + n + n * (n - 1) // 2 + 3 + n * (n - 1) * (n - 2) // 6)


def run(argv):
    if len(argv) != 2:
        raise Deny("missing_file", "usage: fairness.py CASE.json DECLARED.json")
    case, declared = load(argv[0], argv[1])
    return judge(case, declared)


def main(argv=None, out=None, err=None):
    argv = sys.argv[1:] if argv is None else argv
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    try:
        line, rc = run(argv)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    out.write(line + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
