"""'Not used elsewhere' is not 'unused'.

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network, no proof assistant. Reads an authored use-index of named modules and
declarations, and asks of every declaration: may it be deleted?

    {"modules": [{"name": str, "declarations": [str, ...]}, ...],
     "uses": [{"user": "module.decl", "used": "module.decl"}, ...],
     "deleted_modules": [module, ...],
     "roots": ["module.decl", ...]}

A use `{"user": U, "used": D}` says the body of U refers to D. Names are exact
and case-sensitive (no casefold, no trimming). `deleted_modules` is the set of
modules removed by the same change. `roots` are entry points that stay by fiat.

Which declarations does the change really remove? A declaration inside a
deleted module is held back (not removed) when a declaration that is not
removed, other than itself, still uses it. Holding one back can hold back
another, so the held set is computed as a least fixed point: start with no
declaration held, add every deleted-module declaration that a non-removed user
needs, and repeat until nothing changes. A declaration outside the deleted
modules is never removed by the change; it is only judged.

Two arms read the same index:

    Arm A (not used elsewhere)   still_used iff a root, or some use of the
                                 declaration comes from ANOTHER module. Uses
                                 from its own module are never read.
    Arm B (full use-index)       still_used iff a root, or some use comes from
                                 a declaration other than itself whose module
                                 survives the change. Same-module uses count.
                                 A self-reference alone does not hold a
                                 declaration alive. A use from a deleted
                                 module counts only when its user is held
                                 back (see above); a removed user does not
                                 count.

After the arms, the gate checks one safety property of its own result: no
declaration that stays (arm B still_used, or outside the deleted modules) may
use one that arm B calls deletable, other than itself. Any such use fails the
gate.

The class of each declaration comes from the index alone (first match wins):

    root > cross_module_use > same_module_use > deleted_module_only
         > self_only > unused

Mode:
    python3 -B use_gate.py --case DIR [--json]   index.json + declared.json + pins.txt

--case exits 0 only when the observed table equals the declared table row by
row on class, arm_a and arm_b over the same set of declarations, and the safety
check finds no surviving use of a deletable declaration; otherwise 1.

Malformed, unreadable or unpinned input is on_expiry=DENY: exit 2, empty
stdout, one stderr line `DENY <code>: <detail>`. DENY is the only on_expiry
value this gate accepts.
"""

import hashlib
import json
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY = TIMEOUT["on_expiry"]
ON_EXPIRY_ACCEPTED = ("DENY",)

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 6
MAX_MODULES = 32
MAX_DECLS = 256
MAX_USES = 1024

DELETABLE = "deletable"
STILL_USED = "still_used"
VERDICTS = (DELETABLE, STILL_USED)
CLASS_ORDER = ("root", "cross_module_use", "same_module_use", "deleted_module_only", "self_only", "unused")

# Policy for case (iv): deleting a declaration also deletes its own body, so a
# reference from that body to itself is not a use that survives the delete.
SELF_USE_HOLDS = False

INDEX_KEYS = ["deleted_modules", "modules", "roots", "uses"]
MODULE_KEYS = ["declarations", "name"]
USE_KEYS = ["used", "user"]
ROW_KEYS = ["arm_a", "arm_b", "class", "decl"]

CASE_FILES = ("declared.json", "index.json")
PINS_FILE = "pins.txt"
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
MODULE_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
DECL_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,47}")


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ the arms

def norm(name):
    """Lookup key for a declaration name: the exact string, case kept."""
    return name


def users_index(index):
    """Reverse lookup: declaration -> the declarations whose bodies use it, in file order."""
    out = {}
    for user, used in index["uses"]:
        out.setdefault(norm(used), []).append(user)
    return out


def held_back(index, users):
    """Least fixed point: deleted-module declarations that a non-removed user still needs."""
    held = set()
    while True:
        new = set()
        for decl in index["decls"]:
            if index["module_of"][decl] not in index["deleted"] or decl in held:
                continue
            for user in users.get(norm(decl), ()):
                if user == decl:
                    continue
                if index["module_of"][user] not in index["deleted"] or user in held:
                    new.add(decl)
                    break
        if not new:
            break
        held |= new
    return frozenset(held)


def with_held(index, users):
    out = dict(index)
    out["held"] = held_back(index, users)
    return out


def is_root(decl, index):
    return decl in index["roots"]


def arm_a(decl, index, users):
    """Not used elsewhere: only uses from another module are read."""
    if is_root(decl, index):
        return STILL_USED
    home = index["module_of"][decl]
    for user in users.get(norm(decl), ()):
        if index["module_of"][user] != home:
            return STILL_USED
    return DELETABLE


def arm_b(decl, index, users):
    """Full use-index: any use from a surviving declaration other than itself holds it."""
    if is_root(decl, index):
        return STILL_USED
    home = index["module_of"][decl]
    for user in users.get(norm(decl), ()):
        where = index["module_of"][user]
        if user == decl:
            if SELF_USE_HOLDS:
                return STILL_USED
            continue
        if where in index["deleted"]:
            if user not in index["held"]:
                continue
        if where == home:
            return STILL_USED  # a use in its own module
        return STILL_USED  # a use from another surviving module
    return DELETABLE


def matched_classes(decl, index, users):
    """Every class a declaration matches, before CLASS_ORDER is applied."""
    hits = set()
    if is_root(decl, index):
        hits.add("root")
    home = index["module_of"][decl]
    for user in users.get(norm(decl), ()):
        where = index["module_of"][user]
        if user == decl:
            hits.add("self_only")
        elif where in index["deleted"] and user not in index["held"]:
            hits.add("deleted_module_only")
        elif where == home:
            hits.add("same_module_use")
        else:
            hits.add("cross_module_use")
    if not hits:
        hits.add("unused")
    return hits


def classify(decl, index, users):
    hits = matched_classes(decl, index, users)
    for cls in CLASS_ORDER:
        if cls in hits:
            return cls
    raise Deny("internal", "no class matched")


def evaluate(index):
    users = users_index(index)
    index = with_held(index, users)
    rows = []
    for decl in index["decls"]:
        rows.append({"decl": decl, "module": index["module_of"][decl],
                     "deleted_module": index["module_of"][decl] in index["deleted"],
                     "held": decl in index["held"],
                     "class": classify(decl, index, users),
                     "arm_a": arm_a(decl, index, users),
                     "arm_b": arm_b(decl, index, users)})
    return rows


def broken_by_delete_set(rows, arm):
    """Declarations inside a deleted module that the given arm still finds in use."""
    return [r["decl"] for r in rows if r["deleted_module"] and r[arm] == STILL_USED]


def unsafe_uses(rows, index):
    """Safety check on the result: uses from a declaration that stays to one arm B removes.

    A declaration stays unless arm B calls it deletable. Read straight from the
    rows and the use list; it does not reuse the arms or the held set.
    """
    removed = set(r["decl"] for r in rows if r["arm_b"] == DELETABLE)
    return ["%s uses %s" % (user, used) for user, used in index["uses"]
            if user != used and user not in removed and used in removed]


# ------------------------------------------------------------------ parsing

def need_object(obj, where):
    if not isinstance(obj, dict):
        raise Deny("bad_type", "%s is not an object" % where)


def need_list(obj, where):
    if not isinstance(obj, list):
        raise Deny("bad_type", "%s is not a list" % where)


def exact_keys(obj, keys, where):
    if sorted(obj) != keys:
        raise Deny("bad_field", "%s must have exactly the fields %s" % (where, ",".join(keys)))


def parse_ref(ref, module_of, where):
    """A qualified `module.decl` name; type-checked, shape-checked, then looked up."""
    if not isinstance(ref, str):
        raise Deny("bad_type", "%s is not a string" % where)
    parts = ref.split(".")
    if len(parts) != 2 or MODULE_RE.fullmatch(parts[0]) is None or DECL_RE.fullmatch(parts[1]) is None:
        raise Deny("bad_ref", "%s is not a module.decl name" % where)
    if ref not in module_of:
        raise Deny("unknown_decl", "%s names a declaration the index does not declare" % where)
    return ref


def parse_index(obj):
    need_object(obj, "index.json")
    exact_keys(obj, INDEX_KEYS, "index.json")
    modules = obj["modules"]
    need_list(modules, "modules")
    if not modules:
        raise Deny("bad_field", "modules must be a non-empty list")
    if len(modules) > MAX_MODULES:
        raise Deny("too_many", "more than %d modules" % MAX_MODULES)
    module_names = []
    decls = []
    module_of = {}
    for i, mod in enumerate(modules):
        where = "module %d" % i
        need_object(mod, where)
        exact_keys(mod, MODULE_KEYS, where)
        name = mod["name"]
        if not isinstance(name, str):
            raise Deny("bad_type", "%s name is not a string" % where)
        if MODULE_RE.fullmatch(name) is None:
            raise Deny("bad_id", "%s name is not a lower-case module name" % where)
        if name in module_names:
            raise Deny("duplicate_id", "%s repeats a module name" % where)
        module_names.append(name)
        items = mod["declarations"]
        need_list(items, "%s declarations" % where)
        if not items:
            raise Deny("empty_module", "%s declares nothing" % where)
        for j, decl in enumerate(items):
            dwhere = "%s declaration %d" % (where, j)
            if not isinstance(decl, str):
                raise Deny("bad_type", "%s is not a string" % dwhere)
            if DECL_RE.fullmatch(decl) is None:
                raise Deny("bad_id", "%s is not an identifier" % dwhere)
            qualified = "%s.%s" % (name, decl)
            if qualified in module_of:
                raise Deny("duplicate_id", "%s repeats a declaration" % dwhere)
            if len(decls) >= MAX_DECLS:
                raise Deny("too_many", "more than %d declarations" % MAX_DECLS)
            module_of[qualified] = name
            decls.append(qualified)
    uses_in = obj["uses"]
    need_list(uses_in, "uses")
    if len(uses_in) > MAX_USES:
        raise Deny("too_many", "more than %d uses" % MAX_USES)
    uses = []
    seen = set()
    for i, use in enumerate(uses_in):
        where = "use %d" % i
        need_object(use, where)
        exact_keys(use, USE_KEYS, where)
        user = parse_ref(use["user"], module_of, "%s user" % where)
        used = parse_ref(use["used"], module_of, "%s used" % where)
        if (user, used) in seen:
            raise Deny("duplicate_id", "%s repeats a use" % where)
        seen.add((user, used))
        uses.append((user, used))
    deleted_in = obj["deleted_modules"]
    need_list(deleted_in, "deleted_modules")
    deleted = []
    for i, name in enumerate(deleted_in):
        where = "deleted_modules %d" % i
        if not isinstance(name, str):
            raise Deny("bad_type", "%s is not a string" % where)
        if name not in module_names:
            raise Deny("bad_module", "%s names a module the index does not declare" % where)
        if name in deleted:
            raise Deny("duplicate_id", "%s repeats a module" % where)
        deleted.append(name)
    roots_in = obj["roots"]
    need_list(roots_in, "roots")
    roots = []
    for i, ref in enumerate(roots_in):
        where = "roots %d" % i
        ref = parse_ref(ref, module_of, where)
        if ref in roots:
            raise Deny("duplicate_id", "%s repeats a root" % where)
        if module_of[ref] in deleted:
            raise Deny("root_deleted", "%s is a root inside a deleted module" % where)
        roots.append(ref)
    return {"modules": module_names, "decls": decls, "module_of": module_of, "uses": uses,
            "deleted": frozenset(deleted), "deleted_list": deleted, "roots": frozenset(roots),
            "roots_list": roots}


def parse_declared(obj):
    need_object(obj, "declared.json")
    exact_keys(obj, ["declared"], "declared.json")
    items = obj["declared"]
    need_list(items, "declared")
    if not items:
        raise Deny("bad_field", "declared must be a non-empty list")
    if len(items) > MAX_DECLS:
        raise Deny("too_many", "more than %d declared rows" % MAX_DECLS)
    table = {}
    for i, item in enumerate(items):
        where = "declared row %d" % i
        need_object(item, where)
        exact_keys(item, ROW_KEYS, where)
        decl = item["decl"]
        if not isinstance(decl, str):
            raise Deny("bad_type", "%s decl is not a string" % where)
        if decl in table:
            raise Deny("duplicate_id", "%s repeats a declaration" % where)
        cls, a, b = item["class"], item["arm_a"], item["arm_b"]
        if not isinstance(cls, str) or cls not in CLASS_ORDER:
            raise Deny("bad_declared", "%s class is not a known class" % where)
        if not isinstance(a, str) or a not in VERDICTS or not isinstance(b, str) or b not in VERDICTS:
            raise Deny("bad_declared", "%s arm verdict is not deletable or still_used" % where)
        table[decl] = (cls, a, b)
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
    if not isinstance(case_dir, str) or not os.path.isdir(case_dir):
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
    return {r["decl"]: (r["class"], r["arm_a"], r["arm_b"]) for r in rows}


def verdict_counts(table):
    counts = {}
    for row in table.values():
        for cell in row:
            counts[cell] = counts.get(cell, 0) + 1
    return sorted(counts.items())


def compare_tables(observed, declared):
    """Row-by-row, three-column compare over the union of declaration names."""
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
    a_del = sum(1 for r in rows if r["arm_a"] == DELETABLE)
    b_del = sum(1 for r in rows if r["arm_b"] == DELETABLE)
    a_only = sum(1 for r in rows if r["arm_a"] == DELETABLE and r["arm_b"] == STILL_USED)
    b_only = sum(1 for r in rows if r["arm_a"] == STILL_USED and r["arm_b"] == DELETABLE)
    return {"declarations": len(rows), "arm_a_deletable": a_del, "arm_b_deletable": b_del,
            "a_deletable_b_still_used": a_only, "a_still_used_b_deletable": b_only}


# ------------------------------------------------------------------ output

def render(index, rows, diffs, unsafe, ok):
    out = ["# Not used elsewhere is not unused: verdicts", "",
           "TIMEOUT=%s" % json.dumps(TIMEOUT, separators=(",", ":"), sort_keys=True),
           "self-reference alone: %s" % ("holds a declaration" if SELF_USE_HOLDS else "does not hold a declaration"),
           "deleted modules: %s" % (", ".join(index["deleted_list"]) or "-"),
           "roots: %s" % (", ".join(index["roots_list"]) or "-"), "",
           "| declaration | class | arm A (not used elsewhere) | arm B (full use-index) |",
           "|---|---|---|---|"]
    for r in rows:
        name = r["decl"]
        if r["deleted_module"]:
            name += " (deleted module, held)" if r["held"] else " (deleted module)"
        out.append("| %s | %s | %s | %s |" % (name, r["class"], r["arm_a"], r["arm_b"]))
    s = summary(rows)
    out += ["", "## Gate", "",
            "- mode: case",
            "- declarations: %d" % s["declarations"],
            "- arm A deletable: %d; arm B deletable: %d" % (s["arm_a_deletable"], s["arm_b_deletable"]),
            "- arm A deletable but arm B still_used: %d" % s["a_deletable_b_still_used"],
            "- arm A still_used but arm B deletable: %d" % s["a_still_used_b_deletable"],
            "- held back inside a deleted module (the delete set must shrink): %s" % (
                ", ".join(broken_by_delete_set(rows, "arm_b")) or "-"),
            "- surviving uses of an arm B deletable declaration: %d" % len(unsafe),
            "- class order: %s" % " > ".join(CLASS_ORDER),
            "- compare: row by row on class, arm_a and arm_b"]
    for d in diffs:
        out.append("- differs: %s" % d)
    for u in unsafe:
        out.append("- unsafe: %s" % u)
    out.append("- gate: %s" % ("PASS" if ok else "FAIL"))
    return "\n".join(out) + "\n"


def run(argv):
    if ON_EXPIRY not in ON_EXPIRY_ACCEPTED:
        raise Deny("bad_config", "on_expiry must be DENY")
    as_json = False
    args = list(argv)
    if args and args[-1] == "--json":
        as_json = True
        args = args[:-1]
    if len(args) != 2 or args[0] != "--case":
        raise Deny("usage", "python3 -B use_gate.py --case DIR [--json]")
    blobs = load_dir(args[1], CASE_FILES)
    index = parse_index(parse_json_bytes(blobs["index.json"], "index.json"))
    declared = parse_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    rows = evaluate(index)
    diffs = compare_tables(observed_table(rows), declared)
    unsafe = unsafe_uses(rows, index)
    ok = not diffs and not unsafe
    if as_json:
        text = json.dumps({"rows": rows, "summary": summary(rows), "differs": diffs,
                           "broken_by_delete_set": broken_by_delete_set(rows, "arm_b"),
                           "unsafe_uses": unsafe,
                           "gate": "PASS" if ok else "FAIL", "timeout": TIMEOUT},
                          sort_keys=True, indent=1) + "\n"
    else:
        text = render(index, rows, diffs, unsafe, ok)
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
