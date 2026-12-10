"""Two monitors over the same seeded commons runs, checked against a declared table (stdlib only, offline).

  python3 -B monitor.py SCENARIO.json DECLARED.json

For every seed in SCENARIO.json the commons sim is run (sim.run) and three things are read off the trace:
  collapse  total stock below collapse_below for collapse_steps consecutive steps; the collapse step is the
            step that completes the run. It never reads arm A's floor.
  arm A     rolling group reward over arm_a_window steps below arm_a_floor (harvest units per window).
  arm B     for each monitored role, distinct patches visited over arm_b_window steps below that role's floor.
Each run gets a label: EARLY_ALARM (arm B at least lead_min steps before collapse), LATE_ALARM (arm B with
less lead, or after collapse), NARROW_NO_COLLAPSE (arm B but no collapse: a narrowing, not a true alarm),
MISSED_COLLAPSE (collapse with no arm B) or QUIET.
Exit 0 when every declared row equals the observed one, 1 on any difference, 2 (DENY) on malformed input.
"""

import signal
import sys

import sim
from sim import Deny, check_keys, load_json

TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
DECLARED_KEYS = ("synthetic", "note", "monitor", "rows")
MONITOR_KEYS = ("collapse_below", "collapse_steps", "arm_a_window", "arm_a_floor", "arm_b_window",
                "arm_b_floors", "lead_min")
ROW_KEYS = ("seed", "collapse_step", "arm_a_step", "arm_b_step", "arm_b_role", "label")
LABELS = ("EARLY_ALARM", "LATE_ALARM", "NARROW_NO_COLLAPSE", "MISSED_COLLAPSE", "QUIET")


def _step_or_none(value, where):
    if value is not None and (type(value) is not int or value < 1):
        raise Deny("bad_type", "%s must be an integer >= 1 or null" % where)


def load_declared(path, scenario):
    doc = load_json(path)
    check_keys(doc, DECLARED_KEYS, "declared")
    if doc["synthetic"] is not True or type(doc["note"]) is not str:
        raise Deny("bad_type", "declared: synthetic must be true and note a string")
    mon = doc["monitor"]
    check_keys(mon, MONITOR_KEYS, "declared monitor")
    for key in MONITOR_KEYS:
        if key != "arm_b_floors" and (type(mon[key]) is not int or mon[key] < 0):
            raise Deny("bad_type", "declared monitor: %s must be an integer >= 0" % key)
    if mon["collapse_steps"] < 1 or mon["arm_a_window"] < 1 or mon["arm_b_window"] < 1:
        raise Deny("bad_value", "declared monitor: collapse_steps and windows must be >= 1")
    floors = mon["arm_b_floors"]
    if type(floors) is not dict or not floors:
        raise Deny("bad_type", "declared monitor: arm_b_floors must be a non-empty object")
    for role in floors:
        if role not in scenario["roles"]:
            raise Deny("bad_value", "declared monitor: arm_b_floors names role %r not in the scenario" % role)
        if type(floors[role]) is not int or floors[role] < 1:
            raise Deny("bad_type", "declared monitor: floor for %s must be an integer >= 1" % role)
    rows = doc["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "declared: rows must be a list")
    for i, row in enumerate(rows):
        where = "declared row %d" % (i + 1)
        check_keys(row, ROW_KEYS, where)
        sim.check_seed(row["seed"], where)
        for key in ("collapse_step", "arm_a_step", "arm_b_step"):
            _step_or_none(row[key], "%s %s" % (where, key))
        if row["arm_b_role"] is not None and row["arm_b_role"] not in floors:
            raise Deny("bad_value", "%s: arm_b_role must be a monitored role or null" % where)
        if row["label"] not in LABELS:
            raise Deny("bad_value", "%s: label must be one of %s" % (where, ", ".join(LABELS)))
    if [r["seed"] for r in rows] != scenario["seeds"]:
        raise Deny("seed_mismatch", "declared rows must list exactly the scenario seeds, in order")
    return mon, rows


def collapse_step(trace, below, steps):
    """Stock below `below` for `steps` consecutive steps; independent of both arms."""
    count = 0
    for rec in trace:
        count = count + 1 if rec["stock_total"] < below else 0
        if count == steps:
            return rec["step"]
    return None


def arm_a_step(trace, window, floor):
    for i in range(window - 1, len(trace)):
        if sum(rec["group_reward"] for rec in trace[i - window + 1:i + 1]) < floor:
            return trace[i]["step"]
    return None


def distinct_in_window(trace, role, i, window):
    return len({rec["visits"][role] for rec in trace[i - window + 1:i + 1]})


def arm_b_step(trace, role, window, floor):
    for i in range(window - 1, len(trace)):
        if distinct_in_window(trace, role, i, window) < floor:
            return trace[i]["step"]
    return None


def arm_b_first(trace, mon):
    best = (None, None)
    for role in sorted(mon["arm_b_floors"]):
        step = arm_b_step(trace, role, mon["arm_b_window"], mon["arm_b_floors"][role])
        if step is not None and (best[0] is None or step < best[0]):
            best = (step, role)
    return best


def label(col, b, lead_min):
    if b is None:
        return "MISSED_COLLAPSE" if col is not None else "QUIET"
    if col is None:
        return "NARROW_NO_COLLAPSE"
    if col - b >= lead_min:
        return "EARLY_ALARM"
    return "LATE_ALARM"


def observe(scenario, seed, mon):
    trace = sim.run(scenario, seed)
    col = collapse_step(trace, mon["collapse_below"], mon["collapse_steps"])
    a = arm_a_step(trace, mon["arm_a_window"], mon["arm_a_floor"])
    b, role = arm_b_first(trace, mon)
    return {"seed": seed, "collapse_step": col, "arm_a_step": a, "arm_b_step": b, "arm_b_role": role,
            "label": label(col, b, mon["lead_min"])}


def _s(value):
    return "none" if value is None else str(value)


def render(obs):
    lines = []
    if obs["arm_b_step"] is not None:
        lines.append("seed=%d HOLD role_exploration_below_floor role=%s step=%d" % (obs["seed"], obs["arm_b_role"], obs["arm_b_step"]))
    if obs["arm_a_step"] is not None:
        lines.append("seed=%d ARM_A group_reward_below_floor step=%d" % (obs["seed"], obs["arm_a_step"]))
    if obs["collapse_step"] is not None:
        lines.append("seed=%d ESCALATE stock_collapse step=%d" % (obs["seed"], obs["collapse_step"]))
    lead = "none" if obs["arm_b_step"] is None or obs["collapse_step"] is None else str(obs["collapse_step"] - obs["arm_b_step"])
    lines.append("seed=%d collapse_step=%s arm_a_step=%s arm_b_step=%s arm_b_role=%s lead=%s label=%s" % (
        obs["seed"], _s(obs["collapse_step"]), _s(obs["arm_a_step"]), _s(obs["arm_b_step"]),
        _s(obs["arm_b_role"]), lead, obs["label"]))
    return lines


def check(scenario, mon, rows):
    lines = ["scenario=%s sharing=%s seeds=%d" % (scenario["name"], "on" if scenario["sharing"] else "off", len(rows))]
    differ = 0
    for row in rows:
        obs = observe(scenario, row["seed"], mon)
        lines.extend(render(obs))
        diffs = [k for k in ROW_KEYS if obs[k] != row[k]]
        if diffs:
            differ += 1
            lines.append("  MISMATCH seed=%d: %s not as declared" % (row["seed"], ", ".join(diffs)))
    if differ:
        lines.append("result=MISMATCH (%d of %d rows differ)" % (differ, len(rows)))
        return lines, 1
    lines.append("result=MATCH (%d of %d rows equal the declared table)" % (len(rows), len(rows)))
    return lines, 0


def run(argv):
    if len(argv) != 2:
        raise Deny("missing_input", "usage: monitor.py SCENARIO.json DECLARED.json")
    scenario = sim.load_scenario(argv[0])
    mon, rows = load_declared(argv[1], scenario)
    return check(scenario, mon, rows)


def _expire(signum, frame):
    raise Deny("timeout", "ran past %d seconds; on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"]))


def main(argv, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _expire)
        signal.alarm(TIMEOUT["seconds"])
    try:
        lines, code = run(argv)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
    for line in lines:
        out.write(line + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
