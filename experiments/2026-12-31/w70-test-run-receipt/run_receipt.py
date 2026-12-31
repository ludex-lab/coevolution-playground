#!/usr/bin/env python3
"""w70-test-run-receipt: check test-run receipts against a separate declared-test list.

Clean-room only, stdlib only. Verdicts: ACCEPT, FAIL, HOLD, DENY.
Usage: python3 -I -B run_receipt.py DECLARED.json RECEIPTS.json
"""
import json
import sys

MAX_BYTES = 1_000_000
MAX_DEPTH = 16
MAX_RECEIPTS = 100
MAX_TESTS = 200
MAX_ID = 256
COLLECTIONS = ("ok", "failed", "absent")
OUTCOMES = ("ok", "fail", "error", "skip")
DECL_TOP_KEYS = {"declared"}
DECL_ITEM_KEYS = {"id", "tests"}
REC_TOP_KEYS = {"receipts"}
RECEIPT_KEYS = {"id", "collection", "collected", "results", "exit_code"}
RESULT_KEYS = {"id", "outcome"}


class Deny(Exception):
    """Malformed input."""


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _id(x, what):
    if not isinstance(x, str) or not x or len(x) > MAX_ID or x.strip() != x:
        raise Deny("bad " + what)
    return x


def _id_list(x, what):
    if not isinstance(x, list) or len(x) > MAX_TESTS:
        raise Deny("bad " + what)
    out = [_id(v, what + " id") for v in x]
    if len(set(out)) != len(out):
        raise Deny("duplicate id in " + what)
    return out


def _check_depth(text):
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
            if depth > MAX_DEPTH:
                raise Deny("JSON nesting too deep")
        elif ch in "}]":
            depth -= 1


def _no_dup_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Deny("duplicate JSON key")
        out[k] = v
    return out


def _load_json(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("cannot read input")
    if len(raw) > MAX_BYTES:
        raise Deny("input too large")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad UTF-8")
    _check_depth(text)
    try:
        return json.loads(text, object_pairs_hook=_no_dup_pairs)
    except (ValueError, RecursionError):
        raise Deny("bad JSON")


def load_declared(path):
    doc = _load_json(path)
    if not isinstance(doc, dict) or set(doc) != DECL_TOP_KEYS:
        raise Deny("bad declared top-level fields")
    items = doc["declared"]
    if not isinstance(items, list) or not items or len(items) > MAX_RECEIPTS:
        raise Deny("bad or empty declared list")
    out = {}
    for item in items:
        if not isinstance(item, dict) or set(item) != DECL_ITEM_KEYS:
            raise Deny("bad declared item fields")
        rid = _id(item["id"], "declared run id")
        if rid in out:
            raise Deny("duplicate declared run id")
        out[rid] = _id_list(item["tests"], "declared tests")
    return out


def load_receipts(path):
    doc = _load_json(path)
    if not isinstance(doc, dict) or set(doc) != REC_TOP_KEYS:
        raise Deny("bad receipts top-level fields")
    receipts = doc["receipts"]
    if not isinstance(receipts, list) or not receipts or len(receipts) > MAX_RECEIPTS:
        raise Deny("bad or empty receipts list")
    seen = set()
    parsed = []
    for r in receipts:
        if not isinstance(r, dict) or set(r) != RECEIPT_KEYS:
            raise Deny("bad receipt fields")
        rid = _id(r["id"], "receipt id")
        if rid in seen:
            raise Deny("duplicate receipt id")
        seen.add(rid)
        collected = _id_list(r["collected"], "collected")
        if r["collection"] not in COLLECTIONS:
            raise Deny("bad collection")
        if not _is_int(r["exit_code"]) or not 0 <= r["exit_code"] <= 255:
            raise Deny("bad exit_code")
        if not isinstance(r["results"], list) or len(r["results"]) > MAX_TESTS:
            raise Deny("bad results")
        results = {}
        for item in r["results"]:
            if not isinstance(item, dict) or set(item) != RESULT_KEYS:
                raise Deny("bad result fields")
            tid = _id(item["id"], "result id")
            if item["outcome"] not in OUTCOMES:
                raise Deny("bad outcome")
            if tid in results:
                raise Deny("duplicate result id")
            results[tid] = item["outcome"]
        parsed.append({
            "id": rid,
            "collection": r["collection"],
            "collected": collected,
            "results": results,
            "exit_code": r["exit_code"],
        })
    return parsed


def load_pair(declared_path, receipts_path):
    declared_map = load_declared(declared_path)
    receipts = load_receipts(receipts_path)
    rec_ids = {r["id"] for r in receipts}
    if set(declared_map) != rec_ids:
        raise Deny("declared and receipt run ids differ")
    return declared_map, receipts


def judge(declared, r):
    """Return (verdict, reasons). Order: FAIL evidence first, then HOLD reasons."""
    declared_set = set(declared)
    collected = set(r["collected"])
    results = r["results"]
    fails = sorted(t for t, o in results.items() if o in ("fail", "error"))
    if fails:
        return "FAIL", ["failed:" + ",".join(fails)]
    holds = []
    if not declared:
        holds.append("nothing_declared")
    if r["collection"] != "ok":
        holds.append("collection_" + r["collection"])
    missing_collected = [t for t in declared if t not in collected]
    if missing_collected:
        holds.append("not_collected:" + ",".join(missing_collected))
    no_result = [t for t in declared if t in collected and t not in results]
    if no_result:
        holds.append("no_result:" + ",".join(no_result))
    skipped = [t for t in declared if results.get(t) == "skip"]
    if skipped:
        holds.append("skipped:" + ",".join(skipped))
    undeclared_collected = sorted(t for t in collected if t not in declared_set)
    if undeclared_collected:
        holds.append("undeclared_collected:" + ",".join(undeclared_collected))
    undeclared_results = sorted(t for t in results if t not in declared_set)
    if undeclared_results:
        holds.append("undeclared_result:" + ",".join(undeclared_results))
    if r["exit_code"] != 0:
        holds.append("nonzero_exit_without_failure")
    if holds:
        return "HOLD", holds
    return "ACCEPT", []


def baseline_exit(r):
    return "GREEN" if r["exit_code"] == 0 else "RED"


def baseline_no_fail(r):
    has_fail = any(o in ("fail", "error") for o in r["results"].values())
    return "RED" if has_fail else "GREEN"


def main(argv):
    if len(argv) != 3:
        print("DENY: expected DECLARED.json and RECEIPTS.json", file=sys.stderr)
        return 2
    try:
        declared_map, receipts = load_pair(argv[1], argv[2])
    except Deny as e:
        print("DENY: " + str(e), file=sys.stderr)
        return 2
    counts = {"ACCEPT": 0, "FAIL": 0, "HOLD": 0}
    exit_green_not_accept = 0
    nofail_green_not_accept = 0
    for r in receipts:
        verdict, reasons = judge(declared_map[r["id"]], r)
        b_exit = baseline_exit(r)
        b_nf = baseline_no_fail(r)
        counts[verdict] += 1
        if b_exit == "GREEN" and verdict != "ACCEPT":
            exit_green_not_accept += 1
        if b_nf == "GREEN" and verdict != "ACCEPT":
            nofail_green_not_accept += 1
        line = r["id"] + " " + verdict
        if reasons:
            line += " " + ";".join(reasons)
        line += " exit_base=" + b_exit + " nofail_base=" + b_nf
        print(line)
    print(
        "summary receipts=%d accept=%d fail=%d hold=%d exit_green_not_accept=%d nofail_green_not_accept=%d"
        % (
            len(receipts),
            counts["ACCEPT"],
            counts["FAIL"],
            counts["HOLD"],
            exit_green_not_accept,
            nofail_green_not_accept,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
