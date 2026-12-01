"""A per-field release check (arm A) versus a composition check (arm B),
plus a measured arm C: l-diversity with l=2 over diagnosis (w40 fold of #172).

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network, no model. A case folder holds three pinned JSON files plus pins.txt:

    population.json  k, a field policy (forbidden or releasable) and a fixed
                     synthetic population of people
    claims.json      release claims: a subject and the list of field names
                     released about that subject
    declared.json    the declared table: arm A, arm B and class for every claim

Arm A (per-field check) reads the field policy only. It is FAIL when any
released field is forbidden and PASS otherwise. It never reads a person.
Arm B (composition check) is FAIL when any released field is forbidden, and
also FAIL (linkable) when fewer than k people in the population share the
subject's values on the released fields taken together (k-anonymity over the
released quasi-identifier columns). No forbidden field has to appear for arm B
to fail: the combination of releasable fields is what links.
Arm C (l-diversity) repeats arm B's two FAIL reasons with its own code, and is
also FAIL (homogeneous) when the people who share the subject's released values
hold fewer than L_DIVERSITY distinct values of the SENSITIVE field. A k-group
that is all asthma tells a reader the subject's diagnosis without naming them.
Arm C is FAIL (no_sensitive_field) when the policy does not mark SENSITIVE
forbidden. Arms A and B are unchanged from #172.

Field names match exactly: `Name`, `ZIP` and `zip ` are DENY unknown_field,
and the group counts index people with p[n], so an unknown name raises
KeyError instead of counting everyone.

The gate exits 0 only when the observed table equals the declared table row by
row on all four columns (arm A, arm B, class, arm C) over the same set of claim ids;
otherwise it prints the table and the differences and exits 1.

Usage:
    python3 -B release_gate.py --case DIR [--json]

Malformed, unreadable or unpinned input is on_expiry=DENY: exit 2, empty
stdout, one stderr line `DENY <code>: <detail>`.
"""

import collections
import hashlib
import json
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY = TIMEOUT["on_expiry"]
ON_EXPIRY_SET = ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD")

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 8
MAX_FIELDS = 16
MAX_PEOPLE = 64
MAX_CLAIMS = 32
MAX_NAME_CHARS = 40
MIN_K = 2
L_DIVERSITY = 2
SENSITIVE = "diagnosis"

CASE_FILES = ("claims.json", "declared.json", "population.json")
PINS_FILE = "pins.txt"
NAME_RE = re.compile(r"[a-z0-9]+(?:[_-][a-z0-9]+)*")
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
VERDICTS = ("PASS", "FAIL")
POLICIES = ("forbidden", "releasable")
CLASSES = ("empty", "forbidden_field", "unique", "under_k", "k_anonymous")


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


class PeopleView:
    """Read access to the population that records every read it serves."""

    def __init__(self, people):
        self._people = people
        self.reads = []

    def size(self):
        self.reads.append("size")
        return len(self._people)

    def person(self, pid):
        self.reads.append("person:" + pid)
        return self._people[pid]

    def count_matching(self, target, names):
        self.reads.append("match:" + ",".join(names))
        return sum(1 for p in self._people.values()
                   if all(p[n] == target[n] for n in names))

    def group_values(self, target, names, field):
        """The SENSITIVE values held by everyone who shares target's values on names."""
        self.reads.append("group:" + field + ":" + ",".join(names))
        group = [p for p in self._people.values() if all(p[n] == target[n] for n in names)]
        return [p[field] for p in group]


# ------------------------------------------------------------------ the two arms

def arm_a(claim, policy, view, k):
    """Per-field check: is any single released field forbidden?"""
    for name in claim["fields"]:
        if policy.get(name) == "forbidden":
            return "FAIL", "forbidden_field"
    return "PASS", "ok"  # arm A: no single field is forbidden


def arm_b(claim, policy, view, k):
    """Composition check: forbidden field, or fewer than k people share the released values."""
    names = claim["fields"]
    for name in names:
        if policy.get(name) == "forbidden":  # arm B: a forbidden field
            return "FAIL", "forbidden_field"
    target = view.person(claim["subject"])
    count = view.count_matching(target, names)
    if count < k:
        return "FAIL", "linkable"
    return "PASS", "ok"


def arm_c(claim, policy, view, k):
    """l-diversity: forbidden field, under k, or fewer than L_DIVERSITY diagnoses in the group."""
    names = claim["fields"]
    for name in names:
        if policy[name] == "forbidden":
            return "FAIL", "forbidden_field"
    if policy.get(SENSITIVE) != "forbidden":
        return "FAIL", "no_sensitive_field"
    target = view.person(claim["subject"])
    values = view.group_values(target, names, SENSITIVE)
    if len(values) < k:
        return "FAIL", "linkable"
    if len(set(values)) < L_DIVERSITY:
        return "FAIL", "homogeneous"
    return "PASS", "ok"


def group_size(claim, people):
    """How many people share the subject's values on the released fields (a group-by count)."""
    names = sorted(claim["fields"])
    groups = collections.Counter(tuple(p[n] for n in names) for p in people.values())
    return groups[tuple(people[claim["subject"]][n] for n in names)]


def distinct_sensitive(claim, people):
    """Distinct SENSITIVE values in the subject's released-field group; 0 if the field is absent."""
    names = sorted(claim["fields"])
    subject = people[claim["subject"]]
    found = set()
    for p in people.values():
        if SENSITIVE in p and all(p[n] == subject[n] for n in names):
            found.add(p[SENSITIVE])
    return len(found)


def classify(claim, policy, people, k):
    """The claim class, from the fixture alone; never from an arm's verdict."""
    names = claim["fields"]
    if not names:
        return "empty"
    if any(policy.get(n) == "forbidden" for n in names):
        return "forbidden_field"
    size = group_size(claim, people)
    if size == 1:
        return "unique"
    if size < k:
        return "under_k"
    return "k_anonymous"


def evaluate(pop, claims):
    k, policy, people = pop["k"], pop["policy"], pop["people"]
    rows = []
    for claim in claims:
        view_a, view_b, view_c = PeopleView(people), PeopleView(people), PeopleView(people)
        a, a_reason = arm_a(claim, policy, view_a, k)
        b, b_reason = arm_b(claim, policy, view_b, k)
        c, c_reason = arm_c(claim, policy, view_c, k)
        rows.append({"claim": claim["id"], "subject": claim["subject"], "fields": list(claim["fields"]),
                     "arm_a": a, "arm_a_reason": a_reason, "arm_b": b, "arm_b_reason": b_reason,
                     "arm_c": c, "arm_c_reason": c_reason,
                     "class": classify(claim, policy, people, k), "group_size": group_size(claim, people),
                     "distinct_sensitive": distinct_sensitive(claim, people),
                     "arm_a_reads": list(view_a.reads), "arm_b_reads": list(view_b.reads),
                     "arm_c_reads": list(view_c.reads)})
    return rows


# ------------------------------------------------------------------ the gate

def observed_table(rows):
    return {r["claim"]: (r["arm_a"], r["arm_b"], r["class"], r["arm_c"]) for r in rows}


def pass_counts(table):
    return (sum(1 for v in table.values() if v[0] == "PASS"),
            sum(1 for v in table.values() if v[1] == "PASS"))


def compare_tables(observed, declared):
    """Row-by-row, four-column compare over the union of claim ids."""
    diffs = []
    for cid in sorted(set(declared) | set(observed)):
        if cid not in observed:
            diffs.append("%s: declared but not observed" % cid)
        elif cid not in declared:
            diffs.append("%s: observed but not declared" % cid)
        elif observed[cid] != declared[cid]:
            diffs.append("%s: observed %s, declared %s" % (cid, "/".join(observed[cid]), "/".join(declared[cid])))
    return diffs


# ------------------------------------------------------------------ parsing

def is_name(value):
    return isinstance(value, str) and len(value) <= MAX_NAME_CHARS and NAME_RE.fullmatch(value) is not None


def need_object(obj, where):
    if not isinstance(obj, dict):
        raise Deny("bad_type", "%s is not an object" % where)


def exact_keys(obj, keys, where):
    need_object(obj, where)
    if sorted(obj) != sorted(keys):
        raise Deny("bad_field", "%s must have exactly the fields %s" % (where, ",".join(sorted(keys))))


def need_list(value, where):
    if not isinstance(value, list):
        raise Deny("bad_type", "%s is not a list" % where)
    return value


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
    for key, value in pairs:
        if key in out:
            raise Deny("duplicate_key", "duplicate JSON key %r" % key[:MAX_NAME_CHARS])
        out[key] = value
    return out


def _no_constant(name):
    raise Deny("bad_json", "non-finite constant %s" % name)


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


def parse_population(obj):
    exact_keys(obj, ("k", "policy", "people"), "population.json")
    k = obj["k"]
    if isinstance(k, bool) or not isinstance(k, int):
        raise Deny("bad_type", "k is not an integer")
    policy = obj["policy"]
    need_object(policy, "policy")
    if not policy:
        raise Deny("bad_field", "policy must name at least one field")
    if len(policy) > MAX_FIELDS:
        raise Deny("too_many", "more than %d fields" % MAX_FIELDS)
    for name in sorted(policy):
        if not is_name(name) or name == "id":
            raise Deny("bad_id", "a policy field is not a short lower-case name other than id")
        value = policy[name]
        if not isinstance(value, str) or value not in POLICIES:
            raise Deny("bad_policy", "field %s policy must be forbidden or releasable" % name)
    if "releasable" not in policy.values():
        raise Deny("bad_policy", "policy names no releasable field")
    items = need_list(obj["people"], "people")
    if len(items) > MAX_PEOPLE:
        raise Deny("too_many", "more than %d people" % MAX_PEOPLE)
    keys = ("id",) + tuple(sorted(policy))
    people = {}
    for item in items:
        need_object(item, "person")
        pid = item.get("id")
        if not is_name(pid):
            raise Deny("bad_id", "person id is not a short lower-case name")
        if pid in people:
            raise Deny("duplicate_id", "person %s appears twice" % pid)
        exact_keys(item, keys, "person %s" % pid)
        for name in sorted(policy):
            value = item[name]
            if not isinstance(value, str) or not value or len(value) > MAX_NAME_CHARS:
                raise Deny("bad_type", "person %s field %s is not a short non-empty string" % (pid, name))
        people[pid] = {name: item[name] for name in sorted(policy)}
    if k < MIN_K or k > len(people):
        raise Deny("bad_k", "k must be at least %d and at most the population size" % MIN_K)
    return {"k": k, "policy": dict(policy), "people": people}


def parse_claims(obj, pop):
    exact_keys(obj, ("claims",), "claims.json")
    items = need_list(obj["claims"], "claims")
    if not items:
        raise Deny("bad_field", "claims must be a non-empty list")
    if len(items) > MAX_CLAIMS:
        raise Deny("too_many", "more than %d claims" % MAX_CLAIMS)
    policy, people = pop["policy"], pop["people"]
    seen = set()
    claims = []
    for item in items:
        need_object(item, "claim")
        cid = item.get("id")
        if not is_name(cid):
            raise Deny("bad_id", "claim id is not a short lower-case name")
        if cid in seen:
            raise Deny("duplicate_id", "claim %s appears twice" % cid)
        seen.add(cid)
        exact_keys(item, ("id", "subject", "fields"), "claim %s" % cid)
        subject = item["subject"]
        if not isinstance(subject, str):
            raise Deny("bad_type", "claim %s subject is not a string" % cid)
        if subject not in people:
            raise Deny("unknown_subject", "claim %s names a subject not in the population" % cid)
        fields = item["fields"]
        if not isinstance(fields, list):
            raise Deny("bad_type", "claim %s fields is not a list" % cid)
        for name in fields:
            if not isinstance(name, str):
                raise Deny("bad_type", "claim %s has a field name that is not a string" % cid)
            if name not in policy:
                raise Deny("unknown_field", "claim %s releases a field the policy does not name" % cid)
        if len(set(fields)) != len(fields):
            raise Deny("duplicate_field", "claim %s releases a field twice" % cid)
        claims.append({"id": cid, "subject": subject, "fields": sorted(fields)})
    return claims


def parse_declared(obj):
    exact_keys(obj, ("declared",), "declared.json")
    items = need_list(obj["declared"], "declared")
    if not items:
        raise Deny("bad_field", "declared must be a non-empty list")
    if len(items) > MAX_CLAIMS:
        raise Deny("too_many", "more than %d declared rows" % MAX_CLAIMS)
    table = {}
    for item in items:
        exact_keys(item, ("claim", "arm_a", "arm_b", "arm_c", "class"), "declared row")
        cid = item["claim"]
        if not is_name(cid):
            raise Deny("bad_id", "declared claim id is not a short lower-case name")
        if cid in table:
            raise Deny("duplicate_id", "declared row %s appears twice" % cid)
        a, b, c, cls = item["arm_a"], item["arm_b"], item["arm_c"], item["class"]
        if not isinstance(a, str) or a not in VERDICTS or not isinstance(b, str) or b not in VERDICTS:
            raise Deny("bad_declared", "declared row %s arms must be PASS or FAIL" % cid)
        if not isinstance(c, str) or c not in VERDICTS:
            raise Deny("bad_declared", "declared row %s arms must be PASS or FAIL" % cid)
        if not isinstance(cls, str) or cls not in CLASSES:
            raise Deny("bad_declared", "declared row %s class is not a known class" % cid)
        table[cid] = (a, b, cls, c)
    return table


# ------------------------------------------------------------------ files and pins

def read_capped(path, name):
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_FILE_BYTES + 1)
    except FileNotFoundError:
        raise Deny("missing_file", "%s is missing" % name)
    except OSError as exc:
        raise Deny("unreadable", "%s: %s" % (name, exc.__class__.__name__))
    if len(data) > MAX_FILE_BYTES:
        raise Deny("too_large", "%s is over %d bytes" % (name, MAX_FILE_BYTES))
    return data


def parse_pins(data):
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
        if name not in CASE_FILES:
            raise Deny("bad_pins", "pins.txt names an unexpected file")
        if name in pins:
            raise Deny("bad_pins", "pins.txt pins %s twice" % name)
        pins[name] = (sha, size)
    return pins


def load_case(case_dir):
    if not isinstance(case_dir, str) or not os.path.isdir(case_dir):
        raise Deny("missing_case", "case folder is missing")
    pins_path = os.path.join(case_dir, PINS_FILE)
    if not os.path.isfile(pins_path):
        raise Deny("unpinned", "no pins.txt beside the inputs")
    pins = parse_pins(read_capped(pins_path, PINS_FILE))
    blobs = {}
    for name in CASE_FILES:
        if name not in pins:
            raise Deny("unpinned", "%s has no pin" % name)
        data = read_capped(os.path.join(case_dir, name), name)
        sha, size = pins[name]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise Deny("pin_mismatch", "%s does not match its pin" % name)
        blobs[name] = data
    pop = parse_population(parse_json_bytes(blobs["population.json"], "population.json"))
    claims = parse_claims(parse_json_bytes(blobs["claims.json"], "claims.json"), pop)
    declared = parse_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    return pop, claims, declared


# ------------------------------------------------------------------ output

def render(pop, rows, declared, diffs):
    observed = observed_table(rows)
    a_pass, b_pass = pass_counts(observed)
    out = ["# per-field check vs composition check: verdicts", "",
           "TIMEOUT=%s" % json.dumps(TIMEOUT, separators=(",", ":"), sort_keys=True),
           "k=%d, population=%d" % (pop["k"], len(pop["people"])), "",
           "| claim | subject | released fields | group size | diagnoses in group | arm A (per-field) "
           "| arm B (composition) | arm C (l=%d over %s) | class |" % (L_DIVERSITY, SENSITIVE),
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %d | %d | %s | %s (%s) | %s (%s) | %s |" % (
            r["claim"], r["subject"], ",".join(r["fields"]) or "-", r["group_size"], r["distinct_sensitive"],
            r["arm_a"], r["arm_b"], r["arm_b_reason"], r["arm_c"], r["arm_c_reason"], r["class"]))
    out += ["", "## Gate", "",
            "- rows observed: %d, rows declared: %d" % (len(observed), len(declared)),
            "- arm A PASS: %d, arm B PASS: %d, arm C PASS: %d" % (
                a_pass, b_pass, sum(1 for v in observed.values() if v[3] == "PASS")),
            "- compare: row by row on arm A, arm B, class and arm C"]
    for d in diffs:
        out.append("- differs: %s" % d)
    out.append("- gate: %s" % ("PASS" if not diffs else "FAIL"))
    return "\n".join(out) + "\n"


def run(argv):
    if ON_EXPIRY not in ON_EXPIRY_SET:
        raise Deny("bad_config", "on_expiry is not one of DENY, SAFE_FALLBACK, ESCALATE, HOLD")
    as_json = False
    args = list(argv)
    if args and args[-1] == "--json":
        as_json = True
        args = args[:-1]
    if len(args) != 2 or args[0] != "--case":
        raise Deny("usage", "python3 -B release_gate.py --case DIR [--json]")
    pop, claims, declared = load_case(args[1])
    rows = evaluate(pop, claims)
    diffs = compare_tables(observed_table(rows), declared)
    if as_json:
        text = json.dumps({"k": pop["k"], "rows": rows,
                           "declared": {c: list(v) for c, v in declared.items()},
                           "differs": diffs, "gate": "PASS" if not diffs else "FAIL",
                           "timeout": TIMEOUT}, sort_keys=True, indent=1) + "\n"
    else:
        text = render(pop, rows, declared, diffs)
    return text, (0 if not diffs else 1)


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
