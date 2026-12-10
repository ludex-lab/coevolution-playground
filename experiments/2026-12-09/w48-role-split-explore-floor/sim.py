"""Seeded commons simulation (stdlib only, offline, SYNTHETIC).

N patches hold stock. A mender role restores the patch it visits; picker roles harvest from the patch they
visit. A patch that no mender has visited within tend_window steps loses `decay` stock per step.
Every role picks its patch by the SAME fixed rule: with probability epsilon_pct/100 a uniformly random patch,
otherwise the patch with the best current estimate (ties: lowest index). Estimates move toward the reward the
role is credited with, by alpha_pct/100. Nothing in the rule changes over time; there is no schedule.

Reward credit (the only thing `sharing` changes):
  sharing off: a role is credited with its own work (mender: stock restored; picker: stock harvested).
  sharing on:  a role is credited with the group harvest taken from the patch it visited this step.

  python3 -B sim.py SCENARIO.json SEED     prints one JSON line per step (the trace)
Malformed input: exit 2, empty stdout, one stderr line "DENY <code>: <detail>".
"""

import json
import random
import sys

MAX_BYTES = 65536
TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
INT_KEYS = ("patches", "steps", "start_stock", "cap", "restore", "harvest", "decay", "tend_window",
            "epsilon_pct", "alpha_pct", "q0")
SCENARIO_KEYS = ("synthetic", "note", "name", "sharing", "roles", "seeds") + INT_KEYS
KINDS = ("mend", "pick")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = " ".join(str(detail).split())


def _no_dupes(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("bad_json", "duplicate key %r" % key)
        out[key] = value
    return out


def _no_constant(name):
    raise Deny("bad_json", "constant %s is not accepted" % name)


def load_json(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("missing_input", "cannot read %s" % path)
    if len(raw) > MAX_BYTES:
        raise Deny("oversized", "%s is over %d bytes" % (path, MAX_BYTES))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % path)
    try:
        return json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except json.JSONDecodeError as exc:
        raise Deny("bad_json", "%s is not valid JSON (line %d, column %d)" % (path, exc.lineno, exc.colno))


def check_keys(obj, keys, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for key in obj:
        if key not in keys:
            raise Deny("unknown_key", "%s has unknown key %r" % (where, key))
    for key in keys:
        if key not in obj:
            raise Deny("missing_key", "%s lacks key %r" % (where, key))


def check_name(name, where):
    if type(name) is not str or not name or not name.isascii() or not all(c.isalnum() or c in "-_" for c in name):
        raise Deny("bad_value", "%s: name %r must be ASCII letters, digits, - or _" % (where, name))


def check_seed(seed, where):
    if type(seed) is not int:
        raise Deny("bad_seed", "%s: seed %r is not an integer" % (where, seed))
    if seed < 0:
        raise Deny("bad_seed", "%s: seed %d is negative" % (where, seed))
    return seed


def validate_scenario(doc):
    check_keys(doc, SCENARIO_KEYS, "scenario")
    if doc["synthetic"] is not True or type(doc["note"]) is not str:
        raise Deny("bad_type", "scenario: synthetic must be true and note a string")
    check_name(doc["name"], "scenario")
    if type(doc["sharing"]) is not bool:
        raise Deny("bad_type", "scenario: sharing must be true or false")
    for key in INT_KEYS:
        if type(doc[key]) is not int or doc[key] < 0:
            raise Deny("bad_type", "scenario: %s must be an integer >= 0" % key)
    if doc["patches"] < 1 or doc["steps"] < 1 or doc["cap"] < 1:
        raise Deny("bad_value", "scenario: patches, steps and cap must be >= 1")
    if doc["epsilon_pct"] > 100 or doc["alpha_pct"] > 100 or doc["start_stock"] > doc["cap"]:
        raise Deny("bad_value", "scenario: epsilon_pct and alpha_pct <= 100, start_stock <= cap")
    roles = doc["roles"]
    if type(roles) is not dict or not roles:
        raise Deny("bad_type", "scenario: roles must be a non-empty object")
    for role in roles:
        check_name(role, "scenario roles")
        if roles[role] not in KINDS:
            raise Deny("bad_value", "scenario: role %s kind must be mend or pick" % role)
    seeds = doc["seeds"]
    if type(seeds) is not list or not seeds:
        raise Deny("bad_type", "scenario: seeds must be a non-empty list")
    for seed in seeds:
        check_seed(seed, "scenario")
    if len(set(seeds)) != len(seeds):
        raise Deny("bad_value", "scenario: seeds repeat")
    return doc


def load_scenario(path):
    return validate_scenario(load_json(path))


def pick(rng, estimates, epsilon_pct):
    """The one fixed policy rule: epsilon-random, otherwise the best current estimate (lowest index on ties)."""
    if rng.randrange(100) < epsilon_pct:
        return rng.randrange(len(estimates))
    best = max(estimates)
    return estimates.index(best)


def run(sc, seed):
    rng = random.Random(seed)
    n = sc["patches"]
    roles = sorted(sc["roles"], key=lambda r: (sc["roles"][r] != "mend", r))
    stock = [sc["start_stock"]] * n
    last_mend = [0] * n
    q = {r: [float(sc["q0"])] * n for r in roles}
    alpha = sc["alpha_pct"] / 100.0
    trace = []
    for t in range(1, sc["steps"] + 1):
        visits = {r: pick(rng, q[r], sc["epsilon_pct"]) for r in roles}
        own = {}
        for r in roles:
            if sc["roles"][r] == "mend":
                p = visits[r]
                gain = min(sc["restore"], sc["cap"] - stock[p])
                stock[p] += gain
                last_mend[p] = t
                own[r] = gain
        taken = [0] * n
        for r in roles:
            if sc["roles"][r] == "pick":
                p = visits[r]
                got = min(sc["harvest"], stock[p])
                stock[p] -= got
                taken[p] += got
                own[r] = got
        for p in range(n):
            if t - last_mend[p] >= sc["tend_window"]:
                stock[p] = max(0, stock[p] - sc["decay"])
        for r in roles:
            credit = taken[visits[r]] if sc["sharing"] else own[r]
            p = visits[r]
            q[r][p] += alpha * (credit - q[r][p])
        trace.append({"step": t, "stock_total": sum(stock), "group_reward": sum(taken),
                      "visits": {r: visits[r] for r in sorted(roles)}})
    return trace


def main(argv, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        if len(argv) != 2:
            raise Deny("missing_input", "usage: sim.py SCENARIO.json SEED")
        sc = load_scenario(argv[0])
        try:
            seed = int(argv[1], 10)
        except ValueError:
            raise Deny("bad_seed", "seed %r is not an integer" % argv[1])
        check_seed(seed, "argument")
        trace = run(sc, seed)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    for rec in trace:
        out.write(json.dumps(rec, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
