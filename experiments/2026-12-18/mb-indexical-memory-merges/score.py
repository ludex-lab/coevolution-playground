"""Scorer for the indexical memory-merge toy (stdlib only).

Runs the 3 stores over both variants of every pair in histories.jsonl and writes metrics.json.
Also runs a Monte Carlo power / predetermination check over regenerated synthetic datasets.
"""
import json, os, random, sys
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate  # noqa: E402
import stores  # noqa: E402

STORE_NAMES = [s.name for s in stores.STORES]
VARIANTS = ["relative", "explicit"]
OUTCOMES = ["correct", "wrong_speaker", "abstain", "missing"]


def classify(pair, variant, store_cls):
    st = store_cls(pair["speakers"])
    st.ingest(pair[variant])
    truth = {(f["owner"], f["relation"]): f["value"] for f in pair["facts"]}
    by_rel = {}
    for f in pair["facts"]:
        by_rel.setdefault(f["relation"], {})[f["owner"]] = f["value"]
    rows = []
    for pr in pair["probes"]:
        key = (pr["owner"], pr["relation"])
        ans = st.retrieve(pr["owner"], pr["relation"])
        if ans == stores.ABSTAIN:
            out = "abstain"
        elif ans is None:
            out = "missing"
        elif ans == truth[key]:
            out = "correct"
        elif ans in [v for o, v in by_rel[pr["relation"]].items() if o != pr["owner"]]:
            out = "wrong_speaker"
        else:
            out = "unmatched"
        rows.append(out)
    return rows


def pair_rates(pair, variant, store_cls):
    rows = classify(pair, variant, store_cls)
    n = len(rows)
    c = {o: rows.count(o) for o in OUTCOMES}
    c["unmatched"] = rows.count("unmatched")
    wrong = c["wrong_speaker"] / n
    abst = (c["abstain"] + c["missing"]) / n
    return {
        "false_merge_write": wrong,
        "wrong_speaker": wrong,
        "abstain_missing": abst,
        "total_miss": wrong + abst,
        "unmatched": c["unmatched"] / n,
        "n": n,
    }


METRICS = ["false_merge_write", "wrong_speaker", "abstain_missing", "total_miss"]


def evaluate(pairs):
    """Return per-pair rates: rates[pair_index][store][variant] = {...}."""
    out = []
    for p in pairs:
        d = {}
        for cls in stores.STORES:
            d[cls.name] = {v: pair_rates(p, v, cls) for v in VARIANTS}
        out.append((p["stratum"], d))
    return out


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def pct(sorted_xs, q):
    if not sorted_xs:
        return None
    k = (len(sorted_xs) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (k - lo)


def boot_ci(values, iters, rng):
    n = len(values)
    stats = []
    for _ in range(iters):
        stats.append(mean([values[rng.randrange(n)] for _ in range(n)]))
    stats.sort()
    return [round(pct(stats, 0.025), 6), round(pct(stats, 0.975), 6)]


def r6(x):
    return round(x, 6)


def summarize(ev, strata, iters, seed):
    rng = random.Random(seed)
    table = {}
    for stratum in strata + ["all"]:
        idx = [i for i, (s, _) in enumerate(ev) if stratum == "all" or s == stratum]
        table[stratum] = {}
        for st in STORE_NAMES:
            cell = {}
            for m in METRICS:
                rel = [ev[i][1][st]["relative"][m] for i in idx]
                exp = [ev[i][1][st]["explicit"][m] for i in idx]
                dif = [a - b for a, b in zip(rel, exp)]
                cell[m] = {
                    "relative": r6(mean(rel)),
                    "explicit": r6(mean(exp)),
                    "delta": r6(mean(dif)),
                    "delta_ci95": boot_ci(dif, iters, rng),
                }
            table[stratum][st] = cell
    return table


def criteria(ev, strata, iters, seed, with_ci=True):
    rng = random.Random(seed)
    s12 = [d for s, d in ev if s in ("direct_first_person", "reciprocal_second_person")]
    s3 = [d for s, d in ev if s == "quoted_relayed_speech"]
    s4 = [d for s, d in ev if s == "group_chat_ambiguous"]

    def delta(rows, st, m):
        return [r[st]["relative"][m] - r[st]["explicit"][m] for r in rows]

    # M1
    m1_fm = delta(s12, "phrase_keyed", "false_merge_write")
    m1_ws = delta(s12, "phrase_keyed", "wrong_speaker")
    m1_fm_ci = boot_ci(m1_fm, iters, rng) if with_ci else None
    m1_ws_ci = boot_ci(m1_ws, iters, rng) if with_ci else None
    m1 = mean(m1_fm) >= 0.40 and mean(m1_ws) >= 0.40
    if with_ci:
        m1 = m1 and m1_fm_ci[0] > 0 and m1_ws_ci[0] > 0
    # H1
    h1_so = delta(s3, "speaker_only", "wrong_speaker")
    h1_red = [r["speaker_only"]["relative"]["wrong_speaker"] - r["context_scoped"]["relative"]["wrong_speaker"] for r in s3]
    h1_so_ci = boot_ci(h1_so, iters, rng) if with_ci else None
    h1_red_ci = boot_ci(h1_red, iters, rng) if with_ci else None
    h1 = mean(h1_so) >= 0.25 and mean(h1_red) >= 0.20
    if with_ci:
        h1 = h1 and (h1_red_ci[0] > 0 or h1_red_ci[1] < 0)
    # H2
    h2_miss = mean([r["context_scoped"]["relative"]["total_miss"] for r in s4])
    h2_gap = mean(delta(s4, "context_scoped", "total_miss"))
    h2 = h2_miss <= 0.15 and h2_gap <= 0.05
    return {
        "M1": {"status": "HELD" if m1 else "FAILED",
               "false_merge_write_delta": r6(mean(m1_fm)), "false_merge_write_delta_ci95": m1_fm_ci,
               "wrong_speaker_delta": r6(mean(m1_ws)), "wrong_speaker_delta_ci95": m1_ws_ci,
               "pairs": len(s12)},
        "H1": {"status": "HELD" if h1 else "FAILED",
               "speaker_only_wrong_speaker_delta": r6(mean(h1_so)), "speaker_only_wrong_speaker_delta_ci95": h1_so_ci,
               "reduction_speaker_only_minus_context_scoped": r6(mean(h1_red)), "reduction_ci95": h1_red_ci,
               "speaker_only_relative_wrong_speaker": r6(mean([r["speaker_only"]["relative"]["wrong_speaker"] for r in s3])),
               "context_scoped_relative_wrong_speaker": r6(mean([r["context_scoped"]["relative"]["wrong_speaker"] for r in s3])),
               "pairs": len(s3)},
        "H2": {"status": "HELD" if h2 else "FAILED",
               "context_scoped_relative_total_miss": r6(h2_miss),
               "context_scoped_explicit_total_miss": r6(mean([r["context_scoped"]["explicit"]["total_miss"] for r in s4])),
               "context_scoped_relative_abstain_missing": r6(mean([r["context_scoped"]["relative"]["abstain_missing"] for r in s4])),
               "context_scoped_relative_wrong_speaker": r6(mean([r["context_scoped"]["relative"]["wrong_speaker"] for r in s4])),
               "relative_minus_explicit_total_miss_gap": r6(h2_gap),
               "pairs": len(s4)},
    }


def power_check(cfg):
    sims = cfg["power_simulations"]
    held = {"M1": 0, "H1": 0, "H2": 0}
    h2_miss = []
    for k in range(sims):
        c2 = dict(cfg)
        c2["data_seed"] = cfg["power_seed"] + k
        pairs = generate.generate(c2)
        ev = evaluate(pairs)
        cr = criteria(ev, cfg["strata"], 0, 0, with_ci=False)
        for key in held:
            held[key] += cr[key]["status"] == "HELD"
        h2_miss.append(cr["H2"]["context_scoped_relative_total_miss"])
    s4_turns_unaddr = []
    return {
        "simulations": sims,
        "note": "criteria evaluated on point estimates only (no bootstrap) in the Monte Carlo",
        "M1_held_fraction": r6(held["M1"] / sims),
        "H1_held_fraction": r6(held["H1"] / sims),
        "H2_held_fraction": r6(held["H2"] / sims),
        "H2_context_scoped_relative_total_miss_mean": r6(mean(h2_miss)),
        "H2_context_scoped_relative_total_miss_min": r6(min(h2_miss)),
        "H2_context_scoped_relative_total_miss_max": r6(max(h2_miss)),
    }


def load_histories(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main():
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    pairs = load_histories(os.path.join(HERE, "histories.jsonl"))
    ev = evaluate(pairs)
    unmatched = sum(d[st][v]["unmatched"] for _, d in ev for st in STORE_NAMES for v in VARIANTS)
    out = {
        "pairs": len(pairs),
        "stores": STORE_NAMES,
        "bootstrap_iterations": cfg["bootstrap_iterations"],
        "bootstrap_seed": cfg["bootstrap_seed"],
        "unmatched_value_answers": r6(unmatched),
        "by_stratum": summarize(ev, cfg["strata"], cfg["bootstrap_iterations"], cfg["bootstrap_seed"]),
        "criteria": criteria(ev, cfg["strata"], cfg["bootstrap_iterations"], cfg["bootstrap_seed"] + 1),
        "power_check": power_check(cfg),
    }
    with open(os.path.join(HERE, "metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("wrote metrics.json")


if __name__ == "__main__":
    main()
