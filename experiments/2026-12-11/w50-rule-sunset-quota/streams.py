"""streams: seeded random valid inputs for gate/oracle agreement checks.

Test-side helper only; it imports neither rulebook_gate nor oracle.
"""
import random

SEED = 4950
IDS_ODD = ("n\n%d", "n\t%d", "n\u00e9%d", "n\u2028%d")


def make_stream(rng):
    agents = ["a%d" % (i + 1) for i in range(rng.randint(1, 4))]
    days = rng.randint(4, 14)
    case = {
        "agents": agents, "days": days, "as_of_day": 0,
        "sunset_days": rng.randint(1, 5), "quota_per_agent": rng.randint(1, 3),
        "book_cap": rng.randint(2, 5), "window_days": rng.randint(1, 4),
        "max_creates_per_agent": rng.randint(1, 2),
        "create_cost_actions": rng.randint(1, 3), "renew_cost_actions": rng.randint(1, 2),
        "actions_per_agent_day": rng.randint(2, 7),
        "on_zombie": rng.choice(["HOLD", "ESCALATE"]), "on_unmeasured": "HOLD",
    }
    directives = ["require", "forbid", "set:1", "set:2"]
    rules = []
    top = 0
    for i in range(rng.randint(0, 3)):
        r = {"id": "r%d" % i, "owner": rng.choice(agents), "scope": rng.choice("st"),
             "key": rng.choice("xy"), "directive": rng.choice(directives),
             "created_day": rng.randint(0, 2)}
        top = max(top, r["created_day"])
        if rng.random() < 0.3:
            r["renewed_day"] = r["created_day"] + rng.randint(0, 1)
            top = max(top, r["renewed_day"])
        if rng.random() < 0.15:
            r["retired_day"] = r["created_day"] + rng.randint(0, 2)
            top = max(top, r["retired_day"])
        rules.append(r)
    owners = {r["id"]: r["owner"] for r in rules}
    events = []
    day, seq, made = 0, 0, 0
    for _ in range(rng.randint(0, 12)):
        day = min(days, day + rng.choice([0, 0, 1, 1, 2, 3]))
        seq += rng.choice([1, 1, 2])
        op = rng.choice(["create", "create", "create", "renew", "retire", "apply", "apply"])
        if op != "create" and not owners:
            op = "create"
        e = {"day": day, "seq": seq, "op": op}
        if op == "create":
            made += 1
            pattern = rng.choice(IDS_ODD) if rng.random() < 0.05 else "n%d"
            e["rule_id"] = pattern % made
            e["agent"] = rng.choice(agents)
            e["scope"] = rng.choice("st")
            e["key"] = rng.choice("xy")
            e["directive"] = rng.choice(directives)
            owners[e["rule_id"]] = e["agent"]
        else:
            e["rule_id"] = rng.choice(sorted(owners))
            e["agent"] = owners[e["rule_id"]] if op in ("renew", "retire") else rng.choice(agents)
        if rng.random() < 0.9:
            e["actions_spent"] = rng.randint(0, 4)
        events.append(e)
        top = max(top, day)
    case["as_of_day"] = min(days, top + rng.randint(0, 3))
    return case, {"rules": rules}, {"events": events}


def corpus(n=3000, seed=SEED):
    rng = random.Random(seed)
    return [make_stream(rng) for _ in range(n)]
