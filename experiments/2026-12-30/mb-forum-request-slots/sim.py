"""Clean-room stdlib toy: a forum with three message slots per round.

Idea only, loosely inspired by arXiv 2612.45269. No code from the paper's
repository is used. Zero model calls.
"""
import hashlib
import random
from fractions import Fraction

N_AGENTS = 8
N_FACTS = 12
N_NEEDS = 4
N_ROUNDS = 16
WINDOW = 6
ARMS = ("request", "random", "no-repeat", "random-2")
THRESHOLD = Fraction(1, 5)
CAVEAT = "beating random broadcast does not show that requests themselves add value."

LOCKED_LABEL = "mb-forum-request-slots|locked|2026-12-30"
CALIBRATION_LABEL = "mb-forum-request-slots|calibration|2026-12-30"
AUDIT_LABEL = "mb-forum-request-slots|audit|2026-12-30"
N_SEEDS = 100
N_BATCHES = 40


def derive(label):
    return int.from_bytes(hashlib.sha256(label.encode("utf-8")).digest(), "big")


def locked_seeds():
    return [derive(LOCKED_LABEL + "|%d" % i) for i in range(N_SEEDS)]


def batch_seeds(label, batch):
    return [derive("%s|%d|%d" % (label, batch, i)) for i in range(N_SEEDS)]


def world_rng(seed):
    return random.Random(derive("world|%d" % seed))


def choice_rng(seed, arm):
    return random.Random(derive("choice|%s|%d" % (arm, seed)))


def make_world(seed):
    rng = world_rng(seed)
    holders = []
    for _f in range(N_FACTS):
        holders.append((rng.randrange(N_AGENTS), rng.randrange(N_AGENTS)))
    needs = []
    for _a in range(N_AGENTS):
        needs.append(tuple(sorted(rng.sample(range(N_FACTS), N_NEEDS))))
    listening = []
    for _r in range(N_ROUNDS):
        listening.append(tuple(rng.randrange(2) == 1 for _a in range(N_AGENTS)))
    known = [set() for _a in range(N_AGENTS)]
    for f, pair in enumerate(holders):
        for a in pair:
            known[a].add(f)
    return {
        "holders": holders,
        "needs": needs,
        "listening": listening,
        "known": known,
    }


def rotation(r):
    return ((3 * r) % N_AGENTS, (3 * r + 1) % N_AGENTS, (3 * r + 2) % N_AGENTS)


def snapshot(known):
    return tuple(tuple(sorted(k)) for k in known)


def uniform(rng, facts):
    seq = sorted(facts)
    return seq[rng.randrange(len(seq))]


def run_arm(seed, arm, world=None, trace=False):
    if world is None:
        world = make_world(seed)
    stream_arm = "random" if arm == "random-copy" else arm
    rng = choice_rng(seed, stream_arm)
    known = [set(k) for k in world["known"]]
    needs = world["needs"]
    listening = world["listening"]
    requests = []
    posted_ever = set()
    rounds = []
    start = {
        "known": snapshot(known),
        "needs": tuple(tuple(n) for n in needs),
        "listening": tuple(tuple(x) for x in listening),
        "holders": tuple(tuple(h) for h in world["holders"]),
    }
    for r in range(N_ROUNDS):
        before = [set(k) for k in known]
        first, second, third = rotation(r)
        slots = []
        posted_round = []
        if arm == "request":
            missing = [f for f in needs[first] if f not in before[first]]
            if missing:
                fact = uniform(rng, missing)
                requests.append(fact)
                slots.append({"kind": "request", "agent": first, "fact": fact})
            else:
                slots.append({"kind": "request", "agent": first, "fact": None})
            speakers = (second, third)
        elif arm == "random-2":
            speakers = (second, third)
        else:
            speakers = (first, second, third)
        for sp in speakers:
            avail = before[sp]
            if not avail:
                slots.append({"kind": "post", "agent": sp, "fact": None, "mode": "silent"})
                continue
            mode = "random"
            fact = None
            if arm == "request":
                window = requests[-WINDOW:]
                for cand in reversed(window):
                    if cand in avail and cand not in posted_round:
                        fact = cand
                        mode = "answer"
                        break
            elif arm == "no-repeat":
                fresh = [f for f in avail if f not in posted_ever]
                if fresh:
                    fact = uniform(rng, fresh)
                    mode = "fresh"
            if fact is None:
                fact = uniform(rng, avail)
                mode = "random"
            slots.append({"kind": "post", "agent": sp, "fact": fact, "mode": mode})
            posted_round.append(fact)
            posted_ever.add(fact)
        for a in range(N_AGENTS):
            if listening[r][a]:
                known[a].update(posted_round)
        if trace:
            rounds.append({
                "round": r,
                "slots": slots,
                "before": snapshot(before),
                "after": snapshot(known),
                "requests_seen": list(requests),
            })
    complete = sum(1 for a in range(N_AGENTS) if set(needs[a]) <= known[a])
    out = {"complete": complete, "start": start, "final": snapshot(known)}
    if trace:
        out["rounds"] = rounds
    return out


def evaluate(seeds):
    counts = {arm: 0 for arm in ARMS}
    counts["random-copy"] = 0
    for seed in seeds:
        world = make_world(seed)
        for arm in list(ARMS) + ["random-copy"]:
            counts[arm] += run_arm(seed, arm, world)["complete"]
    total = len(seeds) * N_AGENTS
    fr = {arm: Fraction(counts[arm], total) for arm in counts}
    return {"counts": counts, "fractions": fr, "total_agents": total, "seeds": len(seeds)}


def frac_text(x):
    return "%d/%d" % (x.numerator, x.denominator)


def h1_block(fr):
    diff = fr["request"] - fr["random"]
    outcome = "HELD" if diff >= THRESHOLD else "FAILED"
    return {
        "hypothesis": "H1",
        "rule": "request - random >= 1/5",
        "request_minus_random": frac_text(diff),
        "outcome": outcome,
        "request_minus_no_repeat": frac_text(fr["request"] - fr["no-repeat"]),
        "caveat": CAVEAT,
    }


def prior_set(label):
    batches = []
    held = 0
    sum_rr = Fraction(0)
    sum_rn = Fraction(0)
    for b in range(N_BATCHES):
        res = evaluate(batch_seeds(label, b))
        fr = res["fractions"]
        block = h1_block(fr)
        if block["outcome"] == "HELD":
            held += 1
        rr = fr["request"] - fr["random"]
        rn = fr["request"] - fr["no-repeat"]
        sum_rr += rr
        sum_rn += rn
        batches.append({
            "batch": b,
            "counts": res["counts"],
            "request": frac_text(fr["request"]),
            "random": frac_text(fr["random"]),
            "no_repeat": frac_text(fr["no-repeat"]),
            "random_2": frac_text(fr["random-2"]),
            "h1": block,
        })
    mean_rr = sum_rr / N_BATCHES
    mean_rn = sum_rn / N_BATCHES
    summary = {
        "batches": N_BATCHES,
        "per_batch_count": N_SEEDS,
        "meeting_count": held,
        "prior_held_rate": frac_text(Fraction(held, N_BATCHES)),
        "mean_request_minus_random": frac_text(mean_rr),
        "mean_request_minus_no_repeat": frac_text(mean_rn),
        "caveat": CAVEAT,
        "extreme": held == 0 or held == N_BATCHES,
    }
    return {"summary": summary, "batches": batches}
