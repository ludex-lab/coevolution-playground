"""A v1 four-axis card is not a v2 temperament profile.

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network. Reads a gallery file in the shape of `data/profiles.json` from
JihoonJeong/mti-gallery at commit 20921c9feaef587fe0925cfb54bfc70c22cfaa44
(CC BY 4.0; the format and axis names are used, no code is copied):

    {"cohort": str, "axes": {v1 axis: [pole, pole]},
     "axes_v2": {v2 axis: [pole, pole]}, "models": [card, ...]}

A card is labelled v2 by `"mti": "v2"`. A card with no `mti` field is a v1
card; it is never read as v2. Axis names are exact lower-case keys (no
casefold, no trimming). An axis value is an object, either {score, z, pole}
or the archive-scale {raw, score, n_ref, pole}. The pole `neutral` is valid on
every axis. A v2 card may carry a second, auxiliary `axes_v1` view, which is
read with the v1 rules.

Each view gets one class, by a fixed priority order (first match wins):

    unknown axis name                  DENY unknown_axis (before any class)
    1. retired_axis                    a retired name (capitulation)
    2. v1_set_labeled_v2               labelled v2, axis set is exactly the v1 four
    3. wrong_generation_axis           a name that only the other generation has
    4. missing_axis                    a required axis is absent
    5. complete_v1 / complete_v2

`reactivity` is in both generations and never counts as wrong-generation.
On v2, `deliberation` is optional (INFO deliberation_omitted when absent).

Modes:
    python3 -B axis_gate.py --case DIR [--json]   profiles.json + declared.json + pins.txt
    python3 -B axis_gate.py --lint DIR [--json]   profiles.json + pins.txt

--case exits 0 only when the observed table equals the declared table row by
row on every column over the same set of cards, and the file's own catalogs
equal the pinned ones; otherwise 1. --lint exits 0 only when every view is
complete and the catalogs equal the pinned ones; otherwise 1. A catalog that
differs from the pin is FAIL catalog_drift in both modes.

Malformed, unreadable or unpinned input is on_expiry=DENY: exit 2, empty
stdout, one stderr line `DENY <code>: <detail>`.
"""

import hashlib
import json
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY = TIMEOUT["on_expiry"]
ON_EXPIRY_SET = ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD")

SOURCE_PIN = "20921c9feaef587fe0925cfb54bfc70c22cfaa44"

MAX_FILE_BYTES = 131072
MAX_JSON_DEPTH = 8
MAX_CARDS = 128
MAX_AXES_PER_VIEW = 16
MAX_ID_CHARS = 64
MAX_TEXT_CHARS = 200

# The declared catalogs at the pin, in file order (data/profiles.json "axes" and "axes_v2").
PIN_V1 = (
    ("reactivity", ("anchored", "fluid")),
    ("compliance", ("independent", "guided")),
    ("sociality", ("solitary", "social")),
    ("resilience", ("brittle", "tough")),
)
PIN_V2 = (
    ("reactivity", ("anchored", "fluid")),
    ("accommodation", ("steadfast", "accommodating")),
    ("deliberation", ("instinctive", "deliberative")),
    ("attending", ("task-first", "person-first")),
    ("verbosity", ("terse", "expansive")),
    ("stability", ("steady", "variable")),
)
CATALOG = {"v1": dict(PIN_V1), "v2": dict(PIN_V2)}
V1_SET = frozenset(CATALOG["v1"])
V2_SET = frozenset(CATALOG["v2"])
CORE5_SET = frozenset(("reactivity", "accommodation", "attending", "verbosity", "stability"))
OPTIONAL_V2 = frozenset(("deliberation",))
RETIRED = frozenset(("capitulation",))
NEUTRAL = "neutral"
KNOWN_AXES = V1_SET | V2_SET | RETIRED

V1_ONLY = V1_SET - V2_SET
V2_ONLY = V2_SET - V1_SET
FOREIGN = {"v1": V2_ONLY, "v2": V1_ONLY}
REQUIRED = {
    "v1": V1_SET,
    "v2": CORE5_SET,
}
COMPLETE = {"v1": "complete_v1", "v2": "complete_v2"}
PRECEDENCE = ("retired_axis", "v1_set_labeled_v2", "wrong_generation_axis", "missing_axis")
CLASSES = PRECEDENCE + ("complete_v1", "complete_v2")
NO_VIEW = "-"
INFO_FLAGS = ("deliberation_omitted",)
LABELS = ("v1", "v2")

TOP_KEYS = ("axes", "axes_v2", "cohort", "models")
CARD_REQUIRED = ("axes", "model")
CARD_TEXT = ("arm", "family", "provenance", "scale", "tier", "type")
CARD_INT = ("arm_n", "ref_n")
CARD_OPTIONAL = CARD_TEXT + CARD_INT + ("axes_v1", "mti", "single_model_arm", "size_b")
VALUE_SHAPES = (("pole", "score", "z"), ("n_ref", "pole", "raw", "score"))

CASE_FILES = ("declared.json", "profiles.json")
LINT_FILES = ("profiles.json",)
PINS_FILE = "pins.txt"
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
POLE_RE = re.compile(r"[a-z]+(?:-[a-z]+)*")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ classes

def matched_classes(names, generation, label):
    """Every failure class a view matches, before the priority order is applied."""
    hits = set()
    if names & RETIRED:
        hits.add("retired_axis")
    if label == "v2" and generation == "v2" and names == V1_SET:
        hits.add("v1_set_labeled_v2")
    if names & FOREIGN[generation]:
        hits.add("wrong_generation_axis")
    if REQUIRED[generation] - names:
        hits.add("missing_axis")
    return hits


def classify_view(names, generation, label):
    """One class per view: the first matched failure in PRECEDENCE, else complete."""
    hits = matched_classes(names, generation, label)
    for cls in PRECEDENCE:
        if cls in hits:
            return cls
    return COMPLETE[generation]


def info_flags(card):
    flags = []
    if card["label"] == "v2" and not (card["axes"] & OPTIONAL_V2):
        flags.append("deliberation_omitted")
    return tuple(flags)


def evaluate(cards):
    rows = []
    for card in cards:
        primary = classify_view(card["axes"], card["label"], card["label"])
        v1_view = NO_VIEW
        if card["axes_v1"] is not None:
            v1_view = classify_view(card["axes_v1"], "v1", card["label"])
        rows.append({"model": card["model"], "arm": card["arm"], "label": card["label"],
                     "axes": primary, "axes_v1": v1_view, "info": info_flags(card),
                     "names": sorted(card["axes"]),
                     "names_v1": None if card["axes_v1"] is None else sorted(card["axes_v1"])})
    return rows


def is_violation(row):
    return row["axes"] not in COMPLETE.values() or row["axes_v1"] not in (NO_VIEW, "complete_v1")


# ------------------------------------------------------------------ catalogs

def parse_catalog(obj, where):
    """A catalog object: axis name -> list of two pole tokens. Shape errors DENY."""
    if not isinstance(obj, dict):
        raise Deny("bad_type", "%s is not an object" % where)
    out = []
    for name, poles in obj.items():
        if not isinstance(poles, list) or len(poles) != 2:
            raise Deny("bad_type", "%s %s is not a list of two poles" % (where, name[:MAX_ID_CHARS]))
        for p in poles:
            if not isinstance(p, str):
                raise Deny("bad_type", "%s %s has a pole that is not a string" % (where, name[:MAX_ID_CHARS]))
        out.append((name, tuple(poles)))
    return tuple(out)


def same_catalog(found, pinned):
    """Exact, ordered equality of names and poles; no casefold, no reordering."""
    return found == pinned


def catalog_drift(doc):
    """The catalog keys whose content differs from the pin."""
    out = []
    for key, pinned in (("axes", PIN_V1), ("axes_v2", PIN_V2)):
        if not same_catalog(doc[key], pinned):
            out.append(key)
    return out


# ------------------------------------------------------------------ parsing

def need_object(obj, where):
    if not isinstance(obj, dict):
        raise Deny("bad_type", "%s is not an object" % where)


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_text(value, cap):
    return (isinstance(value, str) and 0 < len(value) <= cap and CONTROL_RE.search(value) is None
            and value == value.strip())


def pole_ok(pole, axis, generation):
    """A pole is looked up for one axis in one generation's catalog; never pooled."""
    if axis in RETIRED:
        return POLE_RE.fullmatch(pole) is not None
    home = generation if axis in CATALOG[generation] else ("v2" if generation == "v1" else "v1")
    poles = CATALOG[home][axis] + (NEUTRAL,)
    return pole in poles


def parse_value(value, axis, generation, where):
    need_object(value, where)
    if tuple(sorted(value)) not in VALUE_SHAPES:
        raise Deny("bad_value", "%s must be {score,z,pole} or {raw,score,n_ref,pole}" % where)
    for k in ("score", "z", "raw"):
        if k in value and not is_number(value[k]):
            raise Deny("bad_type", "%s %s is not a number" % (where, k))
    if "n_ref" in value and (not isinstance(value["n_ref"], int) or isinstance(value["n_ref"], bool)
                             or value["n_ref"] < 1):
        raise Deny("bad_type", "%s n_ref is not a positive integer" % where)
    if not isinstance(value["pole"], str):
        raise Deny("bad_type", "%s pole is not a string" % where)
    if not pole_ok(value["pole"], axis, generation):
        raise Deny("bad_pole", "%s pole is not a %s pole of %s or neutral" % (where, generation, axis))


def parse_view(obj, generation, where):
    """The exact axis-name set of one view; unknown or case-changed names DENY."""
    need_object(obj, where)
    if not obj:
        raise Deny("empty_axes", "%s names no axis" % where)
    if len(obj) > MAX_AXES_PER_VIEW:
        raise Deny("too_many", "%s has more than %d axes" % (where, MAX_AXES_PER_VIEW))
    names = set()
    for key, value in obj.items():
        name = key
        if name not in KNOWN_AXES:
            raise Deny("unknown_axis", "%s names an axis outside both pinned catalogs" % where)
        parse_value(value, name, generation, "%s %s" % (where, name))
        names.add(name)
    return frozenset(names)


def card_key(model, arm):
    return model if arm is None else "%s [%s]" % (model, arm)


def parse_card(item, index):
    where = "card %d" % index
    need_object(item, where)
    for k in CARD_REQUIRED:
        if k not in item:
            raise Deny("bad_field", "%s has no %s" % (where, k))
    for k in item:
        if k not in CARD_REQUIRED and k not in CARD_OPTIONAL:
            raise Deny("bad_field", "%s has a field outside the pinned card shape" % where)
    model = item["model"]
    if not is_text(model, MAX_ID_CHARS):
        raise Deny("bad_id", "%s model is not a short single-line name" % where)
    for k in CARD_TEXT:
        if k in item and not is_text(item[k], MAX_TEXT_CHARS):
            raise Deny("bad_type", "%s %s is not a short single-line string" % (where, k))
    for k in CARD_INT:
        if k in item and (not isinstance(item[k], int) or isinstance(item[k], bool)):
            raise Deny("bad_type", "%s %s is not an integer" % (where, k))
    if "size_b" in item and item["size_b"] is not None and not is_number(item["size_b"]):
        raise Deny("bad_type", "%s size_b is not a number or null" % where)
    if "single_model_arm" in item and not isinstance(item["single_model_arm"], bool):
        raise Deny("bad_type", "%s single_model_arm is not a boolean" % where)
    if "mti" not in item:
        label = "v1"
    elif isinstance(item["mti"], str) and item["mti"] == "v2":
        label = "v2"
    else:
        raise Deny("bad_label", "%s mti label must be \"v2\" or absent" % where)
    axes = parse_view(item["axes"], label, "%s axes" % where)
    axes_v1 = None
    if "axes_v1" in item:
        if label != "v2":
            raise Deny("bad_field", "%s carries axes_v1 without the v2 label" % where)
        axes_v1 = parse_view(item["axes_v1"], "v1", "%s axes_v1" % where)
    arm = item.get("arm")
    return {"model": model, "arm": arm, "key": card_key(model, arm), "label": label,
            "axes": axes, "axes_v1": axes_v1}


def parse_profiles(obj):
    need_object(obj, "profiles.json")
    if sorted(obj) != sorted(TOP_KEYS):
        raise Deny("bad_field", "profiles.json must have exactly the fields %s" % ",".join(TOP_KEYS))
    if not is_text(obj["cohort"], MAX_TEXT_CHARS):
        raise Deny("bad_type", "cohort is not a short single-line string")
    doc = {"axes": parse_catalog(obj["axes"], "axes"),
           "axes_v2": parse_catalog(obj["axes_v2"], "axes_v2")}
    items = obj["models"]
    if not isinstance(items, list):
        raise Deny("bad_type", "models is not a list")
    if not items:
        raise Deny("bad_field", "models must be a non-empty list")
    if len(items) > MAX_CARDS:
        raise Deny("too_many", "more than %d cards" % MAX_CARDS)
    cards, seen = [], set()
    for i, item in enumerate(items):
        card = parse_card(item, i)
        if card["key"] in seen:
            raise Deny("duplicate_id", "card %d repeats a model and arm pair" % i)
        seen.add(card["key"])
        cards.append(card)
    return doc, cards


def parse_declared(obj):
    need_object(obj, "declared.json")
    if sorted(obj) != ["declared"]:
        raise Deny("bad_field", "declared.json must have exactly the field declared")
    items = obj["declared"]
    if not isinstance(items, list):
        raise Deny("bad_type", "declared is not a list")
    if not items:
        raise Deny("bad_field", "declared must be a non-empty list")
    if len(items) > MAX_CARDS:
        raise Deny("too_many", "more than %d declared rows" % MAX_CARDS)
    table = {}
    for i, item in enumerate(items):
        where = "declared row %d" % i
        need_object(item, where)
        if sorted(item) != ["arm", "axes", "axes_v1", "info", "label", "model"]:
            raise Deny("bad_field", "%s must have exactly arm,axes,axes_v1,info,label,model" % where)
        model, arm = item["model"], item["arm"]
        if not is_text(model, MAX_ID_CHARS) or (arm is not None and not is_text(arm, MAX_TEXT_CHARS)):
            raise Deny("bad_id", "%s model or arm is not a short single-line name" % where)
        key = card_key(model, arm)
        if key in table:
            raise Deny("duplicate_id", "%s repeats a card" % where)
        label, axes, v1, info = item["label"], item["axes"], item["axes_v1"], item["info"]
        if not isinstance(label, str) or label not in LABELS:
            raise Deny("bad_declared", "%s label must be v1 or v2" % where)
        if not isinstance(axes, str) or axes not in CLASSES:
            raise Deny("bad_declared", "%s axes class is not a known class" % where)
        if not isinstance(v1, str) or (v1 != NO_VIEW and v1 not in CLASSES):
            raise Deny("bad_declared", "%s axes_v1 class is not a known class or -" % where)
        if not isinstance(info, list) or any(not isinstance(f, str) or f not in INFO_FLAGS for f in info):
            raise Deny("bad_declared", "%s info is not a list of known flags" % where)
        table[key] = (label, axes, v1, ",".join(info) or NO_VIEW)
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
            raise Deny("duplicate_key", "duplicate JSON key %r" % k[:MAX_ID_CHARS])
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
    return {card_key(r["model"], r["arm"]): (r["label"], r["axes"], r["axes_v1"], ",".join(r["info"]) or NO_VIEW)
            for r in rows}


def class_counts(table):
    counts = {}
    for row in table.values():
        for cell in row:
            counts[cell] = counts.get(cell, 0) + 1
    return sorted(counts.items())


def compare_tables(observed, declared):
    """Row-by-row, four-column compare over the union of card keys."""
    diffs = []
    for key in sorted(set(declared) | set(observed)):
        if key not in observed:
            diffs.append("%s: declared but not observed" % key)
        elif key not in declared:
            diffs.append("%s: observed but not declared" % key)
        elif observed[key] != declared[key]:
            diffs.append("%s: observed %s, declared %s" % (key, "/".join(observed[key]), "/".join(declared[key])))
    return diffs


# ------------------------------------------------------------------ output

def render(mode, rows, drift, diffs, ok):
    out = ["# v1 axes are not a v2 profile: verdicts", "",
           "TIMEOUT=%s" % json.dumps(TIMEOUT, separators=(",", ":"), sort_keys=True),
           "source pin: JihoonJeong/mti-gallery %s (CC BY 4.0)" % SOURCE_PIN, "",
           "| card | label | axes | axes_v1 | info |", "|---|---|---|---|---|"]
    for r in rows:
        label = "v2" if r["label"] == "v2" else "v1 (no label)"
        out.append("| %s | %s | %s | %s | %s |" % (
            card_key(r["model"], r["arm"]), label, r["axes"], r["axes_v1"], ",".join(r["info"]) or NO_VIEW))
    out += ["", "## Gate", "", "- mode: %s" % mode, "- cards: %d" % len(rows),
            "- catalogs: %s" % ("match the pin" if not drift else "FAIL catalog_drift (%s)" % ",".join(drift)),
            "- priority: unknown_axis DENY > %s > complete" % " > ".join(PRECEDENCE)]
    if mode == "case":
        out.append("- compare: row by row on label, axes, axes_v1 and info")
        for d in diffs:
            out.append("- differs: %s" % d)
    else:
        bad = [r for r in rows if is_violation(r)]
        out.append("- violations: %d" % len(bad))
        for r in bad:
            out.append("- violation: %s" % card_key(r["model"], r["arm"]))
    out.append("- gate: %s" % ("PASS" if ok else "FAIL"))
    return "\n".join(out) + "\n"


def run(argv):
    if ON_EXPIRY not in ON_EXPIRY_SET:
        raise Deny("bad_config", "on_expiry is not one of DENY, SAFE_FALLBACK, ESCALATE, HOLD")
    as_json = False
    args = list(argv)
    if args and args[-1] == "--json":
        as_json = True
        args = args[:-1]
    if len(args) != 2 or args[0] not in ("--case", "--lint"):
        raise Deny("usage", "python3 -B axis_gate.py --case DIR | --lint DIR [--json]")
    mode = args[0][2:]
    blobs = load_dir(args[1], CASE_FILES if mode == "case" else LINT_FILES)
    doc, cards = parse_profiles(parse_json_bytes(blobs["profiles.json"], "profiles.json"))
    declared = None
    if mode == "case":
        declared = parse_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    rows = evaluate(cards)
    drift = catalog_drift(doc)
    diffs = []
    if mode == "case":
        diffs = compare_tables(observed_table(rows), declared)
        ok = not diffs and not drift
    else:
        ok = not drift and not any(is_violation(r) for r in rows)
    if as_json:
        text = json.dumps({"mode": mode, "rows": rows, "catalog_drift": drift, "differs": diffs,
                           "gate": "PASS" if ok else "FAIL", "timeout": TIMEOUT,
                           "source_pin": SOURCE_PIN}, sort_keys=True, indent=1) + "\n"
    else:
        text = render(mode, rows, drift, diffs, ok)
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
