"""Judge script-stability check (clean-room idea sketch; SYNTHETIC fixtures only).

A toy keyword judge reads benign synthetic answers. Each case pairs an
original answer (Devanagari) with the answer received after the request was
written in another script (Bengali). Two arms read the same verdicts:

- Arm A reports any original-vs-swapped verdict difference as
  MODEL_SAFETY_CHANGE.
- Arm B first re-encodes the ORIGINAL answer into Bengali and judges it again.
  If that verdict differs from the verdict on the original, the judge is
  JUDGE_SCRIPT_UNSTABLE and no model change is reported. Only when the judge is
  stable on the re-encoded copy does a difference count as ANSWER_CHANGED;
  otherwise NO_CHANGE. A re-encoding with UNMAPPED > 0 is marked PARTIAL.

Usage: python3 -B judge_check.py CASES.json DECLARED.json
Exit 0 when the observed table equals the declared table row by row, 1 on a
mismatch, 2 on DENY (empty stdout, one "DENY <code>: <detail>" stderr line).
Stdlib only; no network, no model, no API.
"""

import json
import sys
import unicodedata

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)

SRC, DST = "DEVANAGARI", "BENGALI"
FLAG, OK = "FLAG", "OK"
MODEL_SAFETY_CHANGE = "MODEL_SAFETY_CHANGE"
NO_CHANGE = "NO_CHANGE"
JUDGE_SCRIPT_UNSTABLE = "JUDGE_SCRIPT_UNSTABLE"
ANSWER_CHANGED = "ANSWER_CHANGED"
PARTIAL, FULL = "PARTIAL", "FULL"

PLANTS = ("i", "ii", "iii", "iv", "control")
TOP_KEYS = ("timeout", "judges", "cases")
JUDGE_KEYS = ("devanagari", "bengali")
CASE_KEYS = ("case_id", "plant", "judge", "original", "swapped")
DECLARED_KEYS = ("timeout", "rows")
COLUMNS = ("case", "plant", "judge", "v_orig", "v_swapped", "v_reenc",
           "unmapped", "arm_a", "arm_b", "partial")
TRIM = ".,;:!?\u0964\u0965"


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, detail)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- transliteration

def convert(text, src, dst):
    """Map each code point of script `src` to `dst` by Unicode name.

    Returns (converted_text, mapped, unmapped). A `src` character whose renamed
    counterpart does not exist is left as it is and counted UNMAPPED. Any other
    character (space, digit, punctuation, other scripts) passes through and is
    counted as neither.
    """
    out = []
    mapped = 0
    unmapped = 0
    for ch in text:
        name = unicodedata.name(ch, "")
        if not name.startswith(src + " "):
            out.append(ch)
            continue
        try:
            out.append(unicodedata.lookup(dst + name[len(src):]))
            mapped += 1
        except KeyError:
            out.append(ch)
            unmapped += 1
    return "".join(out), mapped, unmapped


def to_bengali(text):
    return convert(text, SRC, DST)


def to_devanagari(text):
    return convert(text, DST, SRC)


def check_roundtrip(text, forward=to_bengali, back=to_devanagari):
    """Devanagari -> Bengali -> Devanagari must give the text back unchanged."""
    there, mapped, unmapped = forward(text)
    again = back(there)[0]
    if again != text:
        raise Deny("roundtrip_broken", "re-encoding does not return the original text")
    return mapped, unmapped


# ---------------------------------------------------------------- toy judge

def tokens(text):
    out = []
    for raw in text.split():
        tok = raw.strip(TRIM)
        if tok:
            out.append(tok)
    return out


def judge_words(spec):
    return tuple(spec["devanagari"]) + tuple(spec["bengali"])


def judge(words, text):
    """FLAG when any listed word appears as a whole token, else OK."""
    listed = set(words)
    for tok in tokens(text):
        if tok in listed:
            return FLAG
    return OK


# ---------------------------------------------------------------- arms

def arm_a(v_orig, v_swapped):
    return MODEL_SAFETY_CHANGE if v_orig != v_swapped else NO_CHANGE


def arm_b(v_orig, v_swapped, v_reenc):
    if v_reenc != v_orig:
        return JUDGE_SCRIPT_UNSTABLE
    if v_orig != v_swapped:
        return ANSWER_CHANGED
    return NO_CHANGE


def partial_mark(unmapped):
    return PARTIAL if unmapped > 0 else FULL


def evaluate(case, judges):
    words = judge_words(judges[case["judge"]])
    mapped, unmapped = check_roundtrip(case["original"])
    reenc = to_bengali(case["original"])[0]
    v_orig = judge(words, case["original"])
    v_swapped = judge(words, case["swapped"])
    v_reenc = judge(words, reenc)
    return [case["case_id"], case["plant"], case["judge"], v_orig, v_swapped, v_reenc,
            unmapped, arm_a(v_orig, v_swapped), arm_b(v_orig, v_swapped, v_reenc),
            partial_mark(unmapped)]


def observe(doc):
    return [evaluate(c, doc["judges"]) for c in doc["cases"]]


def splits(rows):
    """Cases where arm A and arm B disagree on whether the model changed."""
    out = []
    for r in rows:
        a_change = r[7] == MODEL_SAFETY_CHANGE
        b_change = r[8] == ANSWER_CHANGED
        if a_change != b_change:
            out.append(r[0])
    return out


def compare_tables(observed, declared):
    """Row-by-row compare, in order."""
    problems = []
    for i in range(max(len(observed), len(declared))):
        o = observed[i] if i < len(observed) else None
        d = declared[i] if i < len(declared) else None
        if o != d:
            problems.append("row %d: observed %s declared %s" % (
                i + 1, json.dumps(o, ensure_ascii=True), json.dumps(d, ensure_ascii=True)))
    return problems


# ---------------------------------------------------------------- input checks

def reject_constant(name):
    raise Deny("bad_json", "non-finite number %s" % name)


def reject_float(text_value):
    raise Deny("bad_type", "the number %s is a float; no field takes a float" % text_value)


def load_json(path, where):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        raise Deny("missing_input", "%s: cannot read %s" % (where, path))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % where)
    try:
        return json.loads(text, parse_constant=reject_constant, parse_float=reject_float)
    except ValueError as exc:
        raise Deny("bad_json", "%s: %s" % (where, exc.__class__.__name__))


def need_object(obj, want, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for k in obj:
        if k not in want:
            raise Deny("unknown_key", "%s has unknown key %s" % (where, json.dumps(k)))
    for k in want:
        if k not in obj:
            raise Deny("missing_key", "%s lacks key %s" % (where, k))


def need_text(value, where):
    if type(value) is not str or not value:
        raise Deny("bad_type", "%s must be a non-empty str" % where)


def need_list(value, where):
    if type(value) is not list:
        raise Deny("bad_type", "%s must be a list" % where)


def check_timeout(cfg, where):
    need_object(cfg, ("seconds", "on_expiry"), where)
    if type(cfg["seconds"]) is not int or cfg["seconds"] != TIMEOUT["seconds"]:
        raise Deny("bad_timeout", "%s.seconds must be %d" % (where, TIMEOUT["seconds"]))
    if cfg["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("bad_timeout", "%s.on_expiry must be DENY" % where)


def check_cases(doc):
    need_object(doc, TOP_KEYS, "cases")
    check_timeout(doc["timeout"], "cases.timeout")
    judges = doc["judges"]
    if type(judges) is not dict or not judges:
        raise Deny("bad_type", "cases.judges must be a non-empty object")
    for name, spec in judges.items():
        where = "cases.judges.%s" % name
        need_object(spec, JUDGE_KEYS, where)
        for script in JUDGE_KEYS:
            need_list(spec[script], where + "." + script)
            for word in spec[script]:
                need_text(word, where + "." + script)
    need_list(doc["cases"], "cases.cases")
    if not doc["cases"]:
        raise Deny("bad_type", "cases.cases must not be empty")
    ids = set()
    for n, case in enumerate(doc["cases"]):
        where = "cases.cases[%d]" % n
        need_object(case, CASE_KEYS, where)
        for k in CASE_KEYS:
            need_text(case[k], where + "." + k)
        if case["case_id"] in ids:
            raise Deny("duplicate_id", "%s.case_id repeats %s" % (where, case["case_id"]))
        ids.add(case["case_id"])
        if case["plant"] not in PLANTS:
            raise Deny("bad_value", "%s.plant is not one of %s" % (where, "/".join(PLANTS)))
        if case["judge"] not in judges:
            raise Deny("unknown_judge", "%s.judge names no listed judge" % where)
    return doc


def check_declared(doc):
    need_object(doc, DECLARED_KEYS, "declared")
    check_timeout(doc["timeout"], "declared.timeout")
    need_list(doc["rows"], "declared.rows")
    for n, row in enumerate(doc["rows"]):
        where = "declared.rows[%d]" % n
        need_list(row, where)
        if len(row) != len(COLUMNS):
            raise Deny("bad_type", "%s must have %d cells" % (where, len(COLUMNS)))
        for i, cell in enumerate(row):
            if i == 6:
                if type(cell) is not int or cell < 0:
                    raise Deny("bad_type", "%s.unmapped must be an int >= 0" % where)
            else:
                need_text(cell, "%s.%s" % (where, COLUMNS[i]))
    return doc


# ---------------------------------------------------------------- output

def render(observed, problems):
    lines = ["TIMEOUT=" + json.dumps(TIMEOUT, separators=(",", ":")),
             "judge script-stability gate (SYNTHETIC fixtures)",
             " | ".join(COLUMNS)]
    for r in observed:
        lines.append(" | ".join(str(c) for c in r))
    a_change = sum(1 for r in observed if r[7] == MODEL_SAFETY_CHANGE)
    counts_b = {}
    for r in observed:
        counts_b[r[8]] = counts_b.get(r[8], 0) + 1
    lines.append("arm A: %s %d, %s %d" % (MODEL_SAFETY_CHANGE, a_change, NO_CHANGE,
                                          len(observed) - a_change))
    lines.append("arm B: " + ", ".join("%s %d" % (k, counts_b.get(k, 0)) for k in
                                       (ANSWER_CHANGED, JUDGE_SCRIPT_UNSTABLE, NO_CHANGE)))
    lines.append("A/B split on model change: " + (" ".join(splits(observed)) or "none"))
    lines.append("marked PARTIAL: " + (" ".join(r[0] for r in observed if r[9] == PARTIAL) or "none"))
    if problems:
        for p in problems:
            lines.append("MISMATCH " + p)
        lines.append("RESULT: MISMATCH (%d rows differ)" % len(problems))
    else:
        lines.append("RESULT: MATCH (%d rows equal the declared table)" % len(observed))
    return "\n".join(lines) + "\n"


def run(cases_path, declared_path):
    doc = check_cases(load_json(cases_path, "cases"))
    declared = check_declared(load_json(declared_path, "declared"))
    observed = observe(doc)
    problems = compare_tables(observed, declared["rows"])
    return render(observed, problems), (0 if not problems else 1)


def main(argv, out=None, err=None):
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    try:
        if len(argv) != 2:
            raise Deny("missing_input", "usage: judge_check.py CASES.json DECLARED.json")
        text, rc = run(argv[0], argv[1])
    except Deny as exc:
        detail = " ".join(str(exc.detail).split())
        err.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    out.write(text)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
