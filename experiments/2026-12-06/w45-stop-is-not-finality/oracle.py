"""Independent oracle: a per-op state machine, written apart from arm B.

Arm B (finality_gate.arm_b) replays the previous owner's operation set at the
handoff and asks which mechanisms touched each part. This oracle instead walks
the events once, holds a state per op part (OPEN, MAYBE, SHUT) and stops reading
at the handoff, so ops submitted after it are never seen.

`python3 -B oracle.py` checks agreement with arm B on every plant in cases.json
and on an exhaustive sweep: every valid event order of length 1..6 over a FIXED
15-token alphabet (2 ops), under all 81 provider tables (each of the 4 keys
true, false or undeclared). Exit 0 on full agreement, 1 otherwise.
"""

import itertools
import os
import sys

import finality_gate

HERE = os.path.dirname(os.path.abspath(__file__))
OPEN, MAYBE, SHUT = "OPEN", "MAYBE", "SHUT"
MAX_EVENTS = 6
SWEEP_OPS = ("op1", "op2")
ALPHABET = tuple(
    [(kind, op) for op in SWEEP_OPS for kind in (
        "submit", "complete", "callback_queued", "callback_done",
        "copyback_deferred", "copyback_done")]
    + [("stop_requested", None), ("barrier", None), ("handoff", "owner2")])
VALUES = (True, False, None)
KEY_ORDER = ("stop_retires_queued", "completion_retires_callbacks",
             "completion_retires_copybacks", "barrier_retires_all")


def step(state, value):
    """A retirement mechanism with declared value `value` touches an unfinished part."""
    if state is None or state == SHUT:
        return state
    if value is True:
        return SHUT
    if value is None:
        return MAYBE
    return state


def oracle_verdict(events, provider):
    ops = {}
    order = []
    for kind, arg in events:
        if kind == "handoff":
            break
        if kind == "submit":
            ops[arg] = {"exec": OPEN, "callback": None, "copyback": None, "completed": False}
            order.append(arg)
        elif kind == "complete":
            rec = ops[arg]
            rec["exec"] = SHUT
            rec["completed"] = True
            rec["callback"] = step(rec["callback"], provider.get("completion_retires_callbacks"))
            rec["copyback"] = step(rec["copyback"], provider.get("completion_retires_copybacks"))
        elif kind == "callback_queued":
            rec = ops[arg]
            rec["callback"] = OPEN
            if rec["completed"]:
                rec["callback"] = step(OPEN, provider.get("completion_retires_callbacks"))
        elif kind == "copyback_deferred":
            rec = ops[arg]
            rec["copyback"] = OPEN
            if rec["completed"]:
                rec["copyback"] = step(OPEN, provider.get("completion_retires_copybacks"))
        elif kind == "callback_done":
            ops[arg]["callback"] = SHUT
        elif kind == "copyback_done":
            ops[arg]["copyback"] = SHUT
        elif kind == "stop_requested":
            for rec in ops.values():
                rec["exec"] = step(rec["exec"], provider.get("stop_retires_queued"))
        elif kind == "barrier":
            for rec in ops.values():
                for part in ("exec", "callback", "copyback"):
                    rec[part] = step(rec[part], provider.get("barrier_retires_all"))
    failing, unsure = [], []
    for op in order:
        states = [ops[op][p] for p in ("exec", "callback", "copyback")]
        if OPEN in states:
            failing.append(op)
        elif MAYBE in states:
            unsure.append(op)
    if failing:
        return ("FAIL", "false_finality", ",".join(failing))
    if unsure:
        return ("ESCALATE", "guarantee_unknown", ",".join(unsure))
    return ("PASS", "retired", "-")


def valid_next(seen, has_handoff, token):
    """Fixed invalid-sequence filter: the same rules the strict loader enforces."""
    kind, arg = token
    if kind == "handoff":
        return not has_handoff
    if kind in ("stop_requested", "barrier"):
        return True
    if token in seen:
        return False
    if kind != "submit" and ("submit", arg) not in seen:
        return False
    if kind == "callback_done" and ("callback_queued", arg) not in seen:
        return False
    if kind == "copyback_done" and ("copyback_deferred", arg) not in seen:
        return False
    return True


def sweep_sequences():
    out = []

    def grow(seq, seen, has_handoff):
        if has_handoff:
            out.append(tuple(seq))
        if len(seq) == MAX_EVENTS:
            return
        for token in ALPHABET:
            if valid_next(seen, has_handoff, token):
                seq.append(token)
                grow(seq, seen | {token}, has_handoff or token[0] == "handoff")
                seq.pop()

    grow([], frozenset(), False)
    return out


def provider_tables():
    tables = []
    for values in itertools.product(VALUES, repeat=len(KEY_ORDER)):
        tables.append({k: v for k, v in zip(KEY_ORDER, values) if v is not None})
    return tables


def check_plants():
    path = os.path.join(HERE, "cases.json")
    cases = finality_gate.load_cases(finality_gate.read_file(path, "cases file"))
    bad = []
    for cid, provider, events in cases:
        if oracle_verdict(events, provider) != finality_gate.arm_b(events, provider):
            bad.append(cid)
    return len(cases), bad


def run_sweep():
    seqs = sweep_sequences()
    tables = provider_tables()
    checked, bad = 0, []
    for events in seqs:
        events = list(events)
        for provider in tables:
            checked += 1
            if oracle_verdict(events, provider) != finality_gate.arm_b(events, provider):
                if len(bad) < 5:
                    bad.append((events, provider))
                else:
                    bad.append(None)
    return len(seqs), len(tables), checked, bad


def main():
    n_plants, bad_plants = check_plants()
    print("plants: %d checked, %d disagree" % (n_plants, len(bad_plants)))
    n_seq, n_tab, checked, bad = run_sweep()
    print("sweep alphabet: %d tokens, ops %s, max events %d" % (len(ALPHABET), ",".join(SWEEP_OPS), MAX_EVENTS))
    print("sweep size: %d event orders x %d provider tables = %d checks, %d disagree"
          % (n_seq, n_tab, checked, len(bad)))
    for item in bad[:5]:
        if item:
            print("DISAGREE %s %s" % (item[0], item[1]))
    return 0 if not bad_plants and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
