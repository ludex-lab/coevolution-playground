"""Clean-room deterministic toy: finish versus timed restart."""
import hashlib
import random
from decimal import Decimal, localcontext
from fractions import Fraction

BUDGET = 8
TIMER = 2
N = 80
ARMS = ("finish", "timed_restart", "single_attempt")
LABEL = "mb-finish-vs-timed-restart-2027-01-01"
PRIOR_BATCHES = 40
OFFSETS = {
    "locked": 1_000_000_001,
    "calibration": 11_000_000_001,
    "audit": 21_000_000_001,
    "test": 31_000_000_001,
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def derive_seeds(group, index=0):
    base = OFFSETS[group]
    result = []
    for j in range(N):
        slot = index * N + j
        if not 0 <= slot < 10_000:
            raise ValueError("seed index outside its group")
        text = f"{LABEL}:{group}:{index}:{j}"
        low = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest(), "big") % 1_000
        result.append(base + slot * 1_000 + low)
    return tuple(result)


def locked_seeds():
    return derive_seeds("locked")


def is_locked(seed):
    return OFFSETS["locked"] <= seed < OFFSETS["locked"] + 10_000_000


def stream(seed):
    text = f"{LABEL}:attempts:{seed}"
    value = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest(), "big")
    return random.Random(value)


def draw_attempts(seed, locked_run=False):
    if is_locked(seed) and not locked_run:
        raise ValueError("locked seed used outside the locked workflow")
    rng = stream(seed)
    attempts = []
    for _ in range(BUDGET):
        slow = rng.randrange(5) < 2
        duration = rng.randint(4, 6) if slow else rng.randint(1, 3)
        fail_draw = rng.randrange(20)
        failed = fail_draw < (11 if slow else 5)
        attempts.append((slow, duration, failed))
    return tuple(attempts)


def simulate(arm, attempts, budget=BUDGET):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    remaining = budget
    success = False
    trace = []
    for k, attempt in enumerate(attempts):
        if remaining == 0:
            break
        _slow, duration, failed = attempt
        before = remaining
        if arm == "timed_restart" and duration > TIMER:
            used = min(TIMER, remaining)
            event = "abandoned"
        elif duration > remaining:
            used = remaining
            event = "budget_exhausted"
        else:
            used = duration
            event = "failure" if failed else "success"
        remaining -= used
        trace.append({
            "attempt": k,
            "input": list(attempt),
            "remaining_before": before,
            "used": used,
            "remaining_after": remaining,
            "event": event,
        })
        if event == "success":
            success = True
            break
        if arm == "single_attempt":
            break
    if remaining > 0 and not success and arm != "single_attempt" and len(trace) >= len(attempts):
        raise ValueError("attempt sequence ended with budget remaining")
    return {
        "success": int(success),
        "time_used": budget - remaining,
        "trace": trace,
    }


def fs(value):
    return str(Fraction(value))


def decimal_sqrt(value):
    value = Fraction(value)
    with localcontext() as ctx:
        ctx.prec = 50
        root = (Decimal(value.numerator) / Decimal(value.denominator)).sqrt()
        return format(root, ".6f")


def summarize(episodes):
    n = len(episodes)
    if n != N:
        raise ValueError("expected exactly 80 episodes")
    rates = {
        arm: Fraction(sum(e["arms"][arm]["success"] for e in episodes), n)
        for arm in ARMS
    }
    diffs = [
        e["arms"]["finish"]["success"] - e["arms"]["timed_restart"]["success"]
        for e in episodes
    ]
    mean = Fraction(sum(diffs), n)
    variance = sum((Fraction(d) - mean) ** 2 for d in diffs) / (n - 1)
    mean_variance = variance / n
    return {
        "n": n,
        "rates": {arm: fs(rates[arm]) for arm in ARMS},
        "success_counts": {arm: sum(e["arms"][arm]["success"] for e in episodes) for arm in ARMS},
        "mean_difference": fs(mean),
        "difference_sample_variance": fs(variance),
        "mean_difference_variance": fs(mean_variance),
        "se": decimal_sqrt(mean_variance),
        "finish_wins": sum(d > 0 for d in diffs),
        "ties": sum(d == 0 for d in diffs),
        "finish_losses": sum(d < 0 for d in diffs),
        "verdict": "HELD" if mean > 0 else "FAILED",
    }


def episode(seed, locked_run=False):
    attempts = draw_attempts(seed, locked_run=locked_run)
    return {
        "seed": seed,
        "attempts": [list(a) for a in attempts],
        "arms": {arm: simulate(arm, attempts) for arm in ARMS},
    }


def run_batch(seeds, locked_run=False):
    return [episode(seed, locked_run=locked_run) for seed in seeds]


# Manual attempts: (slow, duration, failed).
def slow_ok(duration=4):
    return (True, duration, False)


def slow_fail(duration=4):
    return (True, duration, True)


def fast_ok(duration=1):
    return (False, duration, False)


def fast_fail(duration=1):
    return (False, duration, True)


def manual_cases():
    # name, attempt sequence, expected (success, time_used) per arm
    bad = [slow_fail()] * 6
    return [
        ("slow success first", [slow_ok(4)] + [fast_ok()] * 7,
         {"finish": (1, 4), "timed_restart": (1, 3), "single_attempt": (1, 4)}),
        ("slow success beats restart", [slow_ok(6), slow_fail()] + bad,
         {"finish": (1, 6), "timed_restart": (0, 8), "single_attempt": (1, 6)}),
        ("fast success first", [fast_ok(2), slow_fail()] + bad,
         {"finish": (1, 2), "timed_restart": (1, 2), "single_attempt": (1, 2)}),
        ("slow failure then fast success", [slow_fail(5), fast_ok(2)] + bad,
         {"finish": (1, 7), "timed_restart": (1, 4), "single_attempt": (0, 5)}),
        ("slow failure then discarded fast success", [slow_fail(5), fast_ok(3)] + bad,
         {"finish": (1, 8), "timed_restart": (0, 8), "single_attempt": (0, 5)}),
        ("fast failure then slow success", [fast_fail(1), slow_ok(6)] + bad,
         {"finish": (1, 7), "timed_restart": (0, 8), "single_attempt": (0, 1)}),
        ("restart frees time for a later success", [slow_ok(6), slow_ok(4)] + [fast_ok()] * 6,
         {"finish": (1, 6), "timed_restart": (1, 5), "single_attempt": (1, 6)}),
        ("success does not fit remaining budget", [slow_fail(6), slow_ok(4)] + [fast_ok()] * 6,
         {"finish": (0, 8), "timed_restart": (1, 5), "single_attempt": (0, 6)}),
        ("one unit remains at abandonment", [fast_fail(1), slow_ok(4)] + bad,
         {"finish": (1, 5), "timed_restart": (0, 8), "single_attempt": (0, 1)}),
        ("exact budget ends in failure", [fast_fail(2), fast_fail(2)] + [fast_fail(2), fast_fail(2)] + [fast_ok()] * 4,
         {"finish": (0, 8), "timed_restart": (0, 8), "single_attempt": (0, 2)}),
    ]
