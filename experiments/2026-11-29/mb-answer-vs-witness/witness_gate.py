"""Answer-only score (arm A) versus a checkable witness (arm B).

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network. A case folder holds three pinned JSON files:

    problems.json  frozen directed graphs, each with a source and a target
    claims.json    prover claims: an answer ("yes" reachable / "no") plus a witness
    key.json       the pinned answer key, used by arm A only

Arm A compares the claimed answer with the key and never reads the witness.
Arm B never reads the key: it is PASS only when the review's deterministic
verifier admits the witness for the claimed answer. A "yes" witness is a path
from source to target over existing edges. A "no" witness is a closed set: it
holds the source, omits the target, and no edge leaves it.

Usage:
    python3 -B witness_gate.py --case DIR [--json]

Exit 0 prints the verdict table. Malformed, unreadable or unpinned input is
on_expiry=DENY: exit 2, empty stdout, one stderr line `DENY <code>: <detail>`.
"""

import hashlib
import json
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY = TIMEOUT["on_expiry"]
ON_EXPIRY_SET = ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD")

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 6
MAX_PROBLEMS = 16
MAX_NODES = 32
MAX_EDGES = 128
MAX_CLAIMS = 32
MAX_WITNESS_NODES = 32
MAX_NAME_CHARS = 40

CASE_FILES = ("claims.json", "key.json", "problems.json")
PINS_FILE = "pins.txt"
NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
ANSWERS = ("yes", "no")
KINDS = ("path", "closed_set")
WANT_KIND = {"yes": "path", "no": "closed_set"}


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ the review

def verify(graph, answer, witness):
    """The review's verifier. Returns (admitted, reason). Never reads a key."""
    if witness is None:
        return False, "missing_witness"
    kind = witness["kind"]
    if kind != WANT_KIND[answer]:
        return False, "kind_mismatch"
    nodes = witness["nodes"]
    for node in nodes:
        if node not in graph["node_set"]:
            return False, "unknown_node"
    if kind == "path":
        return check_path(graph, nodes)
    return check_closed_set(graph, nodes)


def check_path(graph, nodes):
    if not nodes:
        return False, "empty_path"
    if nodes[0] != graph["source"]:
        return False, "wrong_start"
    if nodes[-1] != graph["target"]:
        return False, "wrong_end"
    for u, v in zip(nodes, nodes[1:]):
        if (u, v) not in graph["edge_set"]:
            return False, "edge_absent"
    return True, "ok"


def check_closed_set(graph, nodes):
    held = set(nodes)
    if len(held) != len(nodes):
        return False, "repeated_node"
    if graph["source"] not in held:
        return False, "source_not_in_set"
    if graph["target"] in held:
        return False, "target_in_set"
    for u, v in graph["edges"]:
        if u in held and v not in held:
            return False, "set_open"
    return True, "ok"


# ------------------------------------------------------------------ the two arms

def arm_a(claim, key):
    """Answer-only score: the claimed answer against the pinned key."""
    return "PASS" if claim["answer"] == key[claim["problem"]] else "FAIL"


def arm_b(graph, claim):
    """Witness score: PASS only when the review's verifier admits the witness."""
    admitted, reason = verify(graph, claim["answer"], claim["witness"])
    return ("PASS" if admitted else "FAIL"), reason


def evaluate(problems, claims, key):
    rows = []
    for claim in claims:
        graph = problems[claim["problem"]]
        a = arm_a(claim, key)
        b, reason = arm_b(graph, claim)
        rows.append({"claim": claim["id"], "problem": claim["problem"],
                     "answer": claim["answer"], "key": key[claim["problem"]],
                     "arm_a": a, "arm_b": b, "reason": reason})
    return rows


def summarize(rows):
    def count(pred):
        return sum(1 for r in rows if pred(r))
    return {
        "claims": len(rows),
        "arm_a_pass": count(lambda r: r["arm_a"] == "PASS"),
        "arm_b_pass": count(lambda r: r["arm_b"] == "PASS"),
        "a_pass_b_fail": count(lambda r: r["arm_a"] == "PASS" and r["arm_b"] == "FAIL"),
        "both_pass": count(lambda r: r["arm_a"] == "PASS" and r["arm_b"] == "PASS"),
        "both_fail": count(lambda r: r["arm_a"] == "FAIL" and r["arm_b"] == "FAIL"),
        "a_fail_b_pass": count(lambda r: r["arm_a"] == "FAIL" and r["arm_b"] == "PASS"),
    }


# ------------------------------------------------------------------ parsing

def is_name(value):
    return isinstance(value, str) and len(value) <= MAX_NAME_CHARS and NAME_RE.fullmatch(value) is not None


def exact_keys(obj, keys, code, where):
    if not isinstance(obj, dict):
        raise Deny(code, "%s is not an object" % where)
    if sorted(obj) != sorted(keys):
        raise Deny("bad_field", "%s must have exactly the fields %s" % (where, ",".join(sorted(keys))))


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
            raise Deny("duplicate_key", "duplicate JSON key %r" % k[:MAX_NAME_CHARS])
        out[k] = v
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


def parse_problems(obj):
    exact_keys(obj, ("problems",), "bad_field", "problems.json")
    items = obj["problems"]
    if not isinstance(items, list) or not items:
        raise Deny("bad_field", "problems must be a non-empty list")
    if len(items) > MAX_PROBLEMS:
        raise Deny("too_many", "more than %d problems" % MAX_PROBLEMS)
    problems = {}
    for item in items:
        exact_keys(item, ("id", "nodes", "edges", "source", "target"), "bad_field", "problem")
        pid = item["id"]
        if not is_name(pid):
            raise Deny("bad_id", "problem id is not a short kebab name")
        if pid in problems:
            raise Deny("duplicate_id", "problem %s appears twice" % pid)
        problems[pid] = parse_graph(pid, item)
    return problems


def parse_graph(pid, item):
    nodes, edges = item["nodes"], item["edges"]
    if not isinstance(nodes, list) or not nodes:
        raise Deny("bad_graph", "%s nodes must be a non-empty list" % pid)
    if len(nodes) > MAX_NODES:
        raise Deny("too_many", "%s has more than %d nodes" % (pid, MAX_NODES))
    if not all(is_name(n) for n in nodes):
        raise Deny("bad_graph", "%s has a node that is not a short kebab name" % pid)
    node_set = set(nodes)
    if len(node_set) != len(nodes):
        raise Deny("bad_graph", "%s repeats a node" % pid)
    if not isinstance(edges, list):
        raise Deny("bad_graph", "%s edges must be a list" % pid)
    if len(edges) > MAX_EDGES:
        raise Deny("too_many", "%s has more than %d edges" % (pid, MAX_EDGES))
    pairs = []
    for edge in edges:
        if not (isinstance(edge, list) and len(edge) == 2 and all(isinstance(x, str) for x in edge)):
            raise Deny("bad_graph", "%s has an edge that is not a pair of names" % pid)
        if edge[0] not in node_set or edge[1] not in node_set:
            raise Deny("bad_graph", "%s has an edge on an unknown node" % pid)
        pairs.append((edge[0], edge[1]))
    edge_set = set(pairs)
    if len(edge_set) != len(pairs):
        raise Deny("bad_graph", "%s repeats an edge" % pid)
    source, target = item["source"], item["target"]
    if not isinstance(source, str) or not isinstance(target, str):
        raise Deny("bad_graph", "%s source and target must be names" % pid)
    if source not in node_set or target not in node_set or source == target:
        raise Deny("bad_graph", "%s source and target must be two distinct known nodes" % pid)
    graph = {"id": pid, "nodes": list(nodes), "node_set": node_set, "edges": pairs,
             "edge_set": edge_set, "source": source, "target": target}
    graph["truth"] = "yes" if reachable(graph) else "no"
    return graph


def reachable(graph):
    """Iterative search from the source; used only to check the key."""
    out = {}
    for u, v in graph["edges"]:
        out.setdefault(u, []).append(v)
    seen = {graph["source"]}
    stack = [graph["source"]]
    while stack:
        for v in out.get(stack.pop(), ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return graph["target"] in seen


def parse_key(obj, problems):
    exact_keys(obj, ("key",), "bad_field", "key.json")
    table = obj["key"]
    if not isinstance(table, dict):
        raise Deny("bad_key", "key must be an object")
    for pid, answer in sorted(table.items()):
        if pid not in problems:
            raise Deny("unknown_problem", "key names an unknown problem")
        if not isinstance(answer, str) or answer not in ANSWERS:
            raise Deny("bad_key", "key for %s must be yes or no" % pid)
        if answer != problems[pid]["truth"]:
            raise Deny("key_mismatch", "key for %s disagrees with the frozen graph" % pid)
    for pid in sorted(problems):
        if pid not in table:
            raise Deny("key_missing", "key has no answer for %s" % pid)
    return dict(table)


def parse_claims(obj, problems):
    exact_keys(obj, ("claims",), "bad_field", "claims.json")
    items = obj["claims"]
    if not isinstance(items, list) or not items:
        raise Deny("bad_field", "claims must be a non-empty list")
    if len(items) > MAX_CLAIMS:
        raise Deny("too_many", "more than %d claims" % MAX_CLAIMS)
    seen = set()
    claims = []
    for item in items:
        exact_keys(item, ("id", "problem", "answer", "witness"), "bad_field", "claim")
        cid, pid, answer = item["id"], item["problem"], item["answer"]
        if not is_name(cid):
            raise Deny("bad_id", "claim id is not a short kebab name")
        if cid in seen:
            raise Deny("duplicate_id", "claim %s appears twice" % cid)
        seen.add(cid)
        if not is_name(pid):
            raise Deny("bad_id", "claim %s problem is not a short kebab name" % cid)
        if pid not in problems:
            raise Deny("unknown_problem", "claim %s names an unknown problem" % cid)
        if not isinstance(answer, str) or answer not in ANSWERS:
            raise Deny("bad_answer", "claim %s answer must be yes or no" % cid)
        claims.append({"id": cid, "problem": pid, "answer": answer,
                       "witness": parse_witness(cid, item["witness"])})
    return claims


def parse_witness(cid, witness):
    """Shape only. A well-formed but wrong witness is a FAIL, not a DENY."""
    if witness is None:
        return None
    exact_keys(witness, ("kind", "nodes"), "bad_witness", "claim %s witness" % cid)
    kind, nodes = witness["kind"], witness["nodes"]
    if not isinstance(kind, str) or kind not in KINDS:
        raise Deny("bad_witness", "claim %s witness kind must be path or closed_set" % cid)
    if not isinstance(nodes, list):
        raise Deny("bad_witness", "claim %s witness nodes must be a list" % cid)
    if len(nodes) > MAX_WITNESS_NODES:
        raise Deny("too_many", "claim %s witness has more than %d nodes" % (cid, MAX_WITNESS_NODES))
    if not all(is_name(n) for n in nodes):
        raise Deny("bad_witness", "claim %s witness has a node that is not a short kebab name" % cid)
    return {"kind": kind, "nodes": list(nodes)}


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
    problems = parse_problems(parse_json_bytes(blobs["problems.json"], "problems.json"))
    key = parse_key(parse_json_bytes(blobs["key.json"], "key.json"), problems)
    claims = parse_claims(parse_json_bytes(blobs["claims.json"], "claims.json"), problems)
    return problems, claims, key


# ------------------------------------------------------------------ output

def render(rows, summary):
    out = ["# answer vs witness: verdicts", "",
           "TIMEOUT=%s" % json.dumps(TIMEOUT, separators=(",", ":"), sort_keys=True), "",
           "| claim | problem | answer | key | arm A (answer only) | arm B (witness) | reason |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["claim"], r["problem"], r["answer"], r["key"], r["arm_a"], r["arm_b"], r["reason"]))
    out += ["", "## Counts", ""]
    for k in ("claims", "arm_a_pass", "arm_b_pass", "a_pass_b_fail", "both_pass", "both_fail", "a_fail_b_pass"):
        out.append("- %s: %d" % (k, summary[k]))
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
        raise Deny("usage", "python3 -B witness_gate.py --case DIR [--json]")
    problems, claims, key = load_case(args[1])
    rows = evaluate(problems, claims, key)
    summary = summarize(rows)
    if as_json:
        return json.dumps({"rows": rows, "summary": summary, "timeout": TIMEOUT},
                          sort_keys=True, indent=1) + "\n"
    return render(rows, summary)


def main(argv=None):
    try:
        text = run(sys.argv[1:] if argv is None else argv)
    except Deny as exc:
        detail = " ".join(str(exc.detail).split()) or "refused"
        sys.stderr.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
