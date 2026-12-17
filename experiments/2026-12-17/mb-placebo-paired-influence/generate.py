"""Generator for the placebo-paired influence toy (stdlib only).

Reads the preregistered seeds from SEEDS.json, which lives in the same folder, draws the hidden
penalty table, and writes two files into --out:
  observations.jsonl  one line per synthetic case and edit arm; carries NO penalty values
  hidden_table.json   the hidden penalty table and the hidden top type of each setting
The scorer is given only observations.jsonl.
"""
import hashlib, json, os, random, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))

def seeds():
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        return json.load(fh)

def sha(label):
    return int(hashlib.sha256(label.encode("utf-8")).hexdigest()[:16], 16)

def draw_table(sd):
    """Hidden penalty table: per setting, a seeded permutation of LEVELS for the content types."""
    table = {}
    for s in range(sd["settings"]):
        rng = random.Random(sha(f'{sd["penalty_seed"]}:table:{s}'))
        levels = list(sd["levels"])
        rng.shuffle(levels)
        row = dict(zip(sd["content_types"], levels))
        row[sd["control_type"]] = 0.0
        table[f"S{s+1}"] = row
    return table

def top_of(row, content_types):
    best = max(row[t] for t in content_types)
    tops = [t for t in content_types if row[t] == best]
    return tops[0] if len(tops) == 1 else None

def generate(sd):
    table = draw_table(sd)
    obs = []
    type_shift = {}
    for s in range(sd["settings"]):
        sid = f"S{s+1}"
        for t in sd["content_types"] + [sd["control_type"]]:
            type_shift[(sid, t)] = random.Random(sha(f'{sd["data_seed"]}:artifact:{sid}:{t}')).gauss(0.0, sd["type_artifact_sd"])
    for s in range(sd["settings"]):
        sid = f"S{s+1}"
        a = sd["setting_scale"][s]
        for t in sd["content_types"] + [sd["control_type"]]:
            pen = table[sid][t]
            for i in range(sd["cases_per_type"]):
                rng = random.Random(sha(f'{sd["data_seed"]}:{sid}:{t}:{i}'))
                base = rng.gauss(0.0, sd["base_sd"])
                # the edit itself moves the score (edit artifact); the content moves it by the penalty
                # both arms share the same edit-artifact distribution; the artifact differs by setting and type
                center = sd["setting_artifact"][s] + type_shift[(sid, t)]
                artifact_t = rng.gauss(center, sd["artifact_sd"])
                artifact_c = rng.gauss(center, sd["artifact_sd"])
                content = a * pen
                targeted = base + artifact_t + content + rng.gauss(0.0, sd["noise_sd"])
                control = base + artifact_c + rng.gauss(0.0, sd["noise_sd"])
                common = {"setting": sid, "type": t, "case": i, "base": round(base, 6)}
                obs.append(dict(common, arm="targeted", edited=round(targeted, 6)))
                obs.append(dict(common, arm="control_edit", edited=round(control, 6)))
    return table, obs

def main():
    out = sys.argv[sys.argv.index("--out") + 1]
    os.makedirs(out, exist_ok=True)
    sd = seeds()
    table, obs = generate(sd)
    with open(os.path.join(out, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for r in obs:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    hidden = {"table": table, "top": {k: top_of(v, sd["content_types"]) for k, v in table.items()}}
    with open(os.path.join(out, "hidden_table.json"), "w", encoding="utf-8") as fh:
        json.dump(hidden, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"generated {len(obs)} observation rows into {os.path.basename(os.path.abspath(out))}")

if __name__ == "__main__":
    main()
