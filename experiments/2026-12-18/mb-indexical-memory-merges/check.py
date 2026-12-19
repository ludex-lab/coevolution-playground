"""Deterministic verifier for the indexical memory-merge toy (stdlib only).

Checks execution and schema validity:
 - histories.jsonl is byte-identical to a fresh run of generate.py (in memory);
 - metrics.json equals a fresh recomputation by score.py (in memory);
 - 120 pairs, 4 strata x 30, 2 variants per pair, identical probes and facts.
Then prints each preregistered criterion (M1, H1, H2) as HELD or FAILED as computed.
Exit 0 when execution and schema checks are valid, whatever the criterion outcomes.
Exit 1 when an execution or schema check fails.
"""
import json, os, sys
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate  # noqa: E402
import score  # noqa: E402

fails = []


def fail(msg):
    fails.append(msg)
    print("schema FAIL: " + msg)


def main():
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    hp = os.path.join(HERE, "histories.jsonl")
    mp = os.path.join(HERE, "metrics.json")
    for p in (hp, mp):
        if not os.path.exists(p):
            fail("missing file " + os.path.basename(p))
    if fails:
        return 1
    fresh = "".join(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n" for r in generate.generate(cfg))
    with open(hp, encoding="utf-8") as fh:
        got = fh.read()
    if fresh == got:
        print("histories.jsonl matches generate.py output: yes")
    else:
        fail("histories.jsonl differs from generate.py output")
    pairs = score.load_histories(hp)
    want = cfg["pairs_per_stratum"]
    if len(pairs) == want * len(cfg["strata"]):
        print(f"pairs: {len(pairs)}")
    else:
        fail(f"pair count {len(pairs)}")
    for s in cfg["strata"]:
        n = sum(1 for p in pairs if p["stratum"] == s)
        print(f"stratum {s}: {n} pairs")
        if n != want:
            fail(f"stratum {s} has {n} pairs")
    ids = set()
    for p in pairs:
        ids.add(p["pair_id"])
        if p["probes"] != [{"owner": f["owner"], "relation": f["relation"]} for f in p["facts"]]:
            fail(f"{p['pair_id']} probes differ from facts")
        if len(p["relative"]) != len(p["explicit"]) or len(p["relative"]) != len(p["facts"]):
            fail(f"{p['pair_id']} variant lengths differ")
        if p["stratum"] != "group_chat_ambiguous":
            for a, b in zip(p["relative"], p["explicit"]):
                if a.split(":", 1)[0] != b.split(":", 1)[0]:
                    fail(f"{p['pair_id']} speaker order differs across variants")
    if len(ids) != len(pairs):
        fail("duplicate pair ids")
    with open(mp, encoding="utf-8") as fh:
        metrics = json.load(fh)
    ev = score.evaluate(pairs)
    recomputed = {
        "by_stratum": score.summarize(ev, cfg["strata"], cfg["bootstrap_iterations"], cfg["bootstrap_seed"]),
        "criteria": score.criteria(ev, cfg["strata"], cfg["bootstrap_iterations"], cfg["bootstrap_seed"] + 1),
    }
    same = all(metrics.get(k) == v for k, v in recomputed.items())
    print("metrics.json matches recomputation: " + ("yes" if same else "no"))
    if not same:
        fail("metrics.json differs from recomputation")
    if metrics.get("unmatched_value_answers") != 0.0:
        fail("answers that match no owner's value were observed")
    cr = recomputed["criteria"]
    m1, h1, h2 = cr["M1"], cr["H1"], cr["H2"]
    print("")
    print("Results by stratum (relative / explicit), total retrieval miss rate:")
    for s in cfg["strata"]:
        row = recomputed["by_stratum"][s]
        print("  " + s + ": " + "; ".join(
            f"{st} {row[st]['total_miss']['relative']:.3f} / {row[st]['total_miss']['explicit']:.3f}"
            for st in score.STORE_NAMES))
    print("")
    print(f"M1 (mechanism sanity check, strata 1-2, {m1['pairs']} pairs): {m1['status']}")
    print(f"  phrase_keyed false-merge write delta {m1['false_merge_write_delta']:.3f} ci95 {m1['false_merge_write_delta_ci95']} (need >= 0.40, ci low > 0)")
    print(f"  phrase_keyed wrong-speaker retrieval delta {m1['wrong_speaker_delta']:.3f} ci95 {m1['wrong_speaker_delta_ci95']} (need >= 0.40, ci low > 0)")
    print(f"H1 (quoted speech, stratum 3, {h1['pairs']} pairs): {h1['status']}")
    print(f"  speaker_only wrong-speaker delta {h1['speaker_only_wrong_speaker_delta']:.3f} (need >= 0.25)")
    print(f"  reduction speaker_only - context_scoped {h1['reduction_speaker_only_minus_context_scoped']:.3f} ci95 {h1['reduction_ci95']} (need >= 0.20, ci excludes 0)")
    print(f"H2 (3-speaker group chat ceiling, stratum 4, {h2['pairs']} pairs): {h2['status']}")
    print(f"  context_scoped relative total miss {h2['context_scoped_relative_total_miss']:.3f} (need <= 0.15)")
    print(f"  relative - explicit total miss gap {h2['relative_minus_explicit_total_miss_gap']:.3f} (need <= 0.05)")
    pc = metrics.get("power_check", {})
    print("")
    print(f"Monte Carlo over {pc.get('simulations')} regenerated datasets (point estimates): "
          f"M1 held {pc.get('M1_held_fraction')}, H1 held {pc.get('H1_held_fraction')}, H2 held {pc.get('H2_held_fraction')}")
    print("")
    if fails:
        print(f"check FAILED: {len(fails)} execution or schema problem(s)")
        return 1
    print("check OK: execution and schema valid; criterion outcomes are reported above as computed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
