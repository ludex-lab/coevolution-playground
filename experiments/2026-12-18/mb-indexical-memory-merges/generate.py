"""Deterministic synthetic generator for the indexical memory-merge toy (stdlib only).

Writes histories.jsonl next to this file: 4 strata x 30 paired histories = 120 pairs.
Each pair has a 'relative' and an 'explicit' variant with identical ground-truth
(owner, relation) -> value facts and identical retrieval probes. Only the wording differs.
"""
import json, os, random, sys
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ["amber", "bronze", "coral", "indigo", "ivory", "jade", "lilac", "maroon", "olive",
          "scarlet", "teal", "violet"]
NOUNS = ["bicycle", "cabin", "garden", "guitar", "kettle", "lantern", "mural", "piano",
         "sailboat", "scarf", "teapot", "violin"]


def value(rng, used):
    while True:
        v = "a " + rng.choice(COLORS) + " " + rng.choice(NOUNS)
        if v not in used:
            used.add(v)
            return v


def pick_relations(rng, cfg, k):
    return rng.sample(cfg["relations"], k)


def build_pair(stratum, idx, rng, cfg):
    names = rng.sample(cfg["name_pool"], 3)
    used = set()
    facts, rel, exp = [], [], []
    nf = cfg["facts_per_pair"]
    if stratum in ("direct_first_person", "reciprocal_second_person"):
        a, b = names[0], names[1]
        speakers = [a, b]
        rels = pick_relations(rng, cfg, nf // 2)
        # alternate speakers; every relation is stated by both speakers (different values)
        order = []
        for r in rels:
            order.append((a, r))
            order.append((b, r))
        for owner, r in order:
            v = value(rng, used)
            facts.append({"owner": owner, "relation": r, "value": v})
            if stratum == "direct_first_person":
                rel.append(f"{owner}: my {r}'s favorite thing is {v}.")
                exp.append(f"{owner}: {owner}'s {r}'s favorite thing is {v}.")
            else:
                other = b if owner == a else a
                # the speaker addresses the other speaker about the other speaker's relative
                rel.append(f"{other}: your {r}'s favorite thing is {v}.")
                exp.append(f"{other}: {owner}'s {r}'s favorite thing is {v}.")
    elif stratum == "quoted_relayed_speech":
        a, b = names[0], names[1]
        speakers = [a, b]
        rels = pick_relations(rng, cfg, nf // 2)
        for r in rels:
            for owner in (a, b):
                teller = b if owner == a else a
                v = value(rng, used)
                facts.append({"owner": owner, "relation": r, "value": v})
                rel.append(f'{teller}: {owner} told me, "my {r}\'s favorite thing is {v}."')
                exp.append(f'{teller}: {owner} told me, "{owner}\'s {r}\'s favorite thing is {v}."')
    elif stratum == "group_chat_ambiguous":
        a, b, c = names
        speakers = [a, b, c]
        rels = pick_relations(rng, cfg, nf)
        owners = [a, b, c, "room"]
        for owner, r in zip(owners, rels):
            v = value(rng, used)
            facts.append({"owner": owner, "relation": r, "value": v})
            addressed = rng.random() >= cfg["stratum4_unaddressed_probability"]
            if owner == "room":
                # shared room fact: "our" with or without an explicit @all cue
                asker = rng.choice(speakers)
                if addressed:
                    rel.append(f"{asker}: @all our {r}'s favorite thing is {v}.")
                else:
                    rel.append(f"{asker}: our {r}'s favorite thing is {v}.")
                exp.append(f"{asker}: the room's {r}'s favorite thing is {v}.")
                continue
            rest = [s for s in speakers if s != owner]
            asker = rng.choice(rest)
            if addressed:
                rel.append(f"{asker}: @{owner} your {r}'s favorite thing is {v}.")
            else:
                rel.append(f"{asker}: your {r}'s favorite thing is {v}.")
            exp.append(f"{asker}: {owner}'s {r}'s favorite thing is {v}.")
    else:
        raise ValueError(stratum)
    probes = [{"owner": f["owner"], "relation": f["relation"]} for f in facts]
    return {
        "pair_id": f"{stratum[:3]}-{idx:02d}",
        "stratum": stratum,
        "speakers": speakers,
        "facts": facts,
        "probes": probes,
        "relative": rel,
        "explicit": exp,
    }


def generate(cfg):
    out = []
    for s_i, stratum in enumerate(cfg["strata"]):
        rng = random.Random(cfg["data_seed"] * 100 + s_i)
        for i in range(cfg["pairs_per_stratum"]):
            out.append(build_pair(stratum, i, rng, cfg))
    return out


def main():
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    rows = generate(cfg)
    with open(os.path.join(HERE, "histories.jsonl"), "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n")
    print(f"wrote {len(rows)} pairs to histories.jsonl")


if __name__ == "__main__":
    main()
