"""How far the pinned plant result depends on its parameters (stdlib only, offline, SYNTHETIC).

  python3 -B robustness.py        prints the recorded report (robustness_output.txt is this output)

Every parameter of the plant scenario and of the monitor block is perturbed by -20, -10, +10 and +20 percent,
one at a time (rounded to an integer; unchanged and invalid points are skipped), then by four coherent joint
scalings, then by 300 seeded random joint draws with each parameter independently in [0.8, 1.2] (seed 20261209).
The lead floor L stays 20. At each point the sim and the monitor run on seeds 1..20 with sharing on, and the
sharing-off control runs on the same 20 seeds with the same perturbed numbers.

Claims counted at each point:
  STRICT B   seeds 1-5 all have a collapse and an arm B lead of at least L
  STRICT A   arm A fires on seed 1 and on none of seeds 2-5
  STRICT     both of the above (the claim the declared 5-seed table pins)
  LENIENT    at least 15 of the 20 seeds are EARLY_ALARM
  QUIET      the sharing-off control has no arm B alarm on any of the 20 seeds
"""

import copy
import json
import os
import random
import sys

import monitor
import sim

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = ("patches", "start_stock", "cap", "restore", "harvest", "decay", "tend_window", "epsilon_pct", "alpha_pct", "q0")
MONITOR = ("collapse_below", "collapse_steps", "arm_a_window", "arm_a_floor", "arm_b_window", "arm_b_floor_mender")
RANDOM_SEED = 20261209
RANDOM_DRAWS = 300
FACTORS = (0.8, 0.9, 1.1, 1.2)
SEEDS = tuple(range(1, 21))
LENIENT_MIN = 15
COLUMNS = ("one-at-a-time -10/+10", "one-at-a-time -20/+20", "one-at-a-time all", "joint coherent", "joint random", "all perturbed")


def load_base():
    with open(os.path.join(HERE, "fixtures", "plant", "scenario.json"), encoding="utf-8") as fh:
        scenario = json.load(fh)
    with open(os.path.join(HERE, "fixtures", "plant", "declared.json"), encoding="utf-8") as fh:
        mon = json.load(fh)["monitor"]
    params = {k: scenario[k] for k in WORLD}
    for k in MONITOR[:-1]:
        params[k] = mon[k]
    params["arm_b_floor_mender"] = mon["arm_b_floors"]["mender"]
    return scenario, mon, params


def build(scenario, mon, params):
    sc = copy.deepcopy(scenario)
    sc["seeds"] = list(SEEDS)
    for k in WORLD:
        sc[k] = params[k]
    m = copy.deepcopy(mon)
    for k in MONITOR[:-1]:
        m[k] = params[k]
    m["arm_b_floors"] = {"mender": params["arm_b_floor_mender"]}
    return sc, m


def valid(p):
    return (p["patches"] >= 1 and p["cap"] >= 1 and p["start_stock"] <= p["cap"] and 0 <= p["epsilon_pct"] <= 100
            and 0 <= p["alpha_pct"] <= 100 and p["collapse_steps"] >= 1 and p["arm_a_window"] >= 1
            and p["arm_b_window"] >= 1 and p["arm_b_floor_mender"] >= 1)


def measure(scenario, mon, params):
    sc, m = build(scenario, mon, params)
    obs = [monitor.observe(sc, s, m) for s in SEEDS]
    first5 = obs[:5]
    strict_b = all(o["collapse_step"] is not None and o["arm_b_step"] is not None
                   and o["collapse_step"] - o["arm_b_step"] >= m["lead_min"] for o in first5)
    strict_a = [o["seed"] for o in first5 if o["arm_a_step"] is not None] == [1]
    early = sum(1 for o in obs if o["label"] == "EARLY_ALARM")
    off = dict(sc, sharing=False)
    off_alarms = sum(1 for s in SEEDS if monitor.observe(off, s, m)["arm_b_step"] is not None)
    return {"strict_b": strict_b, "strict_a": strict_a, "strict": strict_b and strict_a, "early": early,
            "lenient": early >= LENIENT_MIN, "off_alarms": off_alarms, "quiet": off_alarms == 0}


def perturbations(params):
    """(set name, parameter, factor, params) in a fixed order; invalid points are returned with params None."""
    out = []
    for key in WORLD + MONITOR:
        for f in FACTORS:
            value = round(params[key] * f)
            if value == params[key] or value < (0 if key in ("decay", "q0") else 1):
                continue
            p = dict(params, **{key: value})
            out.append(("one", key, f, p if valid(p) else None))
    for f in FACTORS:
        p = {k: max(1, round(v * f)) for k, v in params.items()}
        out.append(("joint", "all", f, p if valid(p) else None))
    rng = random.Random(RANDOM_SEED)
    for i in range(RANDOM_DRAWS):
        p = {k: max(1, round(v * rng.uniform(0.8, 1.2))) for k, v in params.items()}
        out.append(("random", "draw%03d" % i, 0, p if valid(p) else None))
    return out


def pct(n, d):
    return "%d/%d (%d%%)" % (n, d, round(100.0 * n / d)) if d else "0/0"


def report():
    scenario, mon, base = load_base()
    lines = ["# robustness of the pinned plant result (SYNTHETIC toy)", "",
             "tuned point: %s" % json.dumps(measure(scenario, mon, base), sort_keys=True)]
    rows = []
    for kind, key, f, p in perturbations(base):
        rows.append((kind, key, f, p, measure(scenario, mon, p) if p is not None else None))
    ran = [r for r in rows if r[4] is not None]
    lines.append("points: %d run, %d skipped as invalid" % (len(ran), len(rows) - len(ran)))
    sets = [
        [r for r in ran if r[0] == "one" and f_in(r[2], (0.9, 1.1))],
        [r for r in ran if r[0] == "one" and f_in(r[2], (0.8, 1.2))],
        [r for r in ran if r[0] == "one"],
        [r for r in ran if r[0] == "joint"],
        [r for r in ran if r[0] == "random"],
        ran,
    ]
    claims = (("STRICT B (seeds 1-5, lead >= L)", "strict_b"), ("STRICT A (arm A on seed 1 only)", "strict_a"),
              ("STRICT (both; the pinned claim)", "strict"), ("LENIENT (>= 15 of 20 seeds EARLY_ALARM)", "lenient"),
              ("sharing-off control quiet (0 of 20 arm B alarms)", "quiet"),
              ("LENIENT and control quiet", None))
    lines += ["", "BEGIN_TABLE", "| claim | " + " | ".join(COLUMNS) + " |", "|---|" + "---|" * len(COLUMNS)]
    lines.append("| points | " + " | ".join(str(len(s)) for s in sets) + " |")
    for label, key in claims:
        cells = []
        for s in sets:
            hits = sum(1 for r in s if (r[4]["lenient"] and r[4]["quiet"] if key is None else r[4][key]))
            cells.append(pct(hits, len(s)))
        lines.append("| %s | %s |" % (label, " | ".join(cells)))
    lines.append("END_TABLE")
    lines += ["", "one at a time, by parameter (perturbed values tried: strict B / lenient / strict A / control quiet)"]
    for key in WORLD + MONITOR:
        rs = [r for r in ran if r[0] == "one" and r[1] == key]
        if rs:
            lines.append("  %-20s tried %d: strict B %d, lenient %d, strict A %d, quiet %d" % (
                key, len(rs), sum(r[4]["strict_b"] for r in rs), sum(r[4]["lenient"] for r in rs),
                sum(r[4]["strict_a"] for r in rs), sum(r[4]["quiet"] for r in rs)))
    lines += ["", "arm A floor sweep at window 10 (seeds 1-5 on which arm A fires; plant, sharing on)"]
    sc5, m5 = build(scenario, mon, base)
    for floor in range(12, 21):
        fired = [s for s in range(1, 6) if monitor.observe(sc5, s, dict(m5, arm_a_floor=floor))["arm_a_step"] is not None]
        lines.append("  arm_a_floor=%-3d fires on %s" % (floor, ",".join(map(str, fired)) if fired else "none"))
    lines += ["", "epsilon_pct sweep, sharing on (EARLY_ALARM of 20 / control arm B alarms of 20)"]
    for eps in (0, 2, 5, 8, 10, 12, 15):
        m = measure(scenario, mon, dict(base, epsilon_pct=eps))
        lines.append("  epsilon_pct=%-3d EARLY %2d / control alarms %2d" % (eps, m["early"], m["off_alarms"]))
    return lines


def f_in(f, options):
    return any(abs(f - o) < 1e-9 for o in options)


def main(argv, out=None):
    out = out or sys.stdout
    for line in report():
        out.write(line + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
