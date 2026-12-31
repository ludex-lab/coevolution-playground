"""Generate result artifacts for mb-forum-request-slots into a new --out folder."""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sim  # noqa: E402
from fractions import Fraction  # noqa: E402

FOOTER = "Do not merge experiment PRs without Ork review."
DAY_HEADER = (
    "# experiments/2026-12-30\n\n"
    "| experiment folder | paper | one-line result |\n"
    "|---|---|---|\n"
)


def deny(msg):
    sys.stderr.write("DENY: %s\n" % msg)
    return 2


def symlink_in_path(path):
    path = os.path.abspath(path)
    cur = os.sep
    for part in path.split(os.sep):
        if not part:
            continue
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            return True
    return False


def check_out(argv):
    if "--out" not in argv:
        return None, deny("missing --out")
    i = argv.index("--out")
    if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
        return None, deny("missing --out value")
    raw = argv[i + 1]
    if symlink_in_path(raw):
        return None, deny("symlink in --out path")
    target = os.path.realpath(raw)
    tool = os.path.realpath(HERE)
    if target == tool:
        return None, deny("--out is the tool folder")
    if target.startswith(tool + os.sep):
        return None, deny("--out is inside the tool folder")
    if tool.startswith(target.rstrip(os.sep) + os.sep):
        return None, deny("--out is above the tool folder")
    if os.path.lexists(raw):
        if os.path.isfile(raw) or not os.path.isdir(raw):
            return None, deny("--out exists and is not a folder")
        if os.listdir(raw):
            return None, deny("--out is not empty")
    return target, None


def sanity(seeds):
    replay_mismatch = 0
    replay_compared = 0
    slot_violations = 0
    request_post_violations = 0
    loss_violations = 0
    start_mismatch = 0
    rounds_seen = 0
    max_slots = 0
    max_request_posts = 0
    for seed in seeds:
        world = sim.make_world(seed)
        starts = []
        for arm in list(sim.ARMS) + ["random-copy"]:
            a = sim.run_arm(seed, arm, world, trace=True)
            b = sim.run_arm(seed, arm, world, trace=True)
            replay_compared += 1
            if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
                replay_mismatch += 1
            starts.append(a["start"])
            prev = a["start"]["known"]
            for rd in a["rounds"]:
                rounds_seen += 1
                nslots = len(rd["slots"])
                max_slots = max(max_slots, nslots)
                if nslots > 3:
                    slot_violations += 1
                posts = [s for s in rd["slots"] if s["kind"] == "post" and s["fact"] is not None]
                if arm == "request":
                    max_request_posts = max(max_request_posts, len(posts))
                    if len(posts) > 2:
                        request_post_violations += 1
                before = rd["before"]
                after = rd["after"]
                if tuple(prev) != tuple(before):
                    loss_violations += 1
                for ag in range(sim.N_AGENTS):
                    if not set(before[ag]) <= set(after[ag]):
                        loss_violations += 1
                    for s in rd["slots"]:
                        if s["kind"] == "post" and s["fact"] is not None and s["fact"] not in before[s["agent"]]:
                            loss_violations += 1
                prev = after
        base = starts[0]
        for st in starts[1:]:
            if st != base:
                start_mismatch += 1
        fresh = sim.make_world(seed)
        fresh_start = {
            "known": sim.snapshot(fresh["known"]),
            "needs": tuple(tuple(n) for n in fresh["needs"]),
            "listening": tuple(tuple(x) for x in fresh["listening"]),
            "holders": tuple(tuple(h) for h in fresh["holders"]),
        }
        if fresh_start != base:
            start_mismatch += 1
    return {
        "deterministic_replay": {
            "runs_compared": replay_compared,
            "mismatches": replay_mismatch,
            "ok": replay_mismatch == 0,
        },
        "slot_capacity": {
            "rounds_observed": rounds_seen,
            "max_slots_in_a_round": max_slots,
            "rounds_over_3_slots": slot_violations,
            "max_fact_posts_in_request_round": max_request_posts,
            "request_rounds_over_2_fact_posts": request_post_violations,
            "ok": slot_violations == 0 and request_post_violations == 0,
        },
        "no_fact_lost": {
            "violations": loss_violations,
            "ok": loss_violations == 0,
        },
        "identical_start": {
            "mismatches": start_mismatch,
            "ok": start_mismatch == 0,
        },
    }


def arm_table(res):
    fr = res["fractions"]
    rows = []
    for arm in list(sim.ARMS) + ["random-copy"]:
        rows.append((arm, res["counts"][arm], res["total_agents"], sim.frac_text(fr[arm])))
    return rows


def day_row(h1):
    text = (
        "H1 %s: request - random = %s (bar 1/5); request - no-repeat = %s; %s"
        % (h1["outcome"], h1["request_minus_random"], h1["request_minus_no_repeat"], h1["caveat"])
    )
    return "| [mb-forum-request-slots](mb-forum-request-slots/) | [arXiv 2612.45269](https://arxiv.org/abs/2612.45269) | %s |" % text


def prior_line(name, summary):
    extra = ""
    if summary["meeting_count"] == 0:
        extra = " The rate is 0/%d." % summary["batches"]
    elif summary["meeting_count"] == summary["batches"]:
        extra = " The rate is %d/%d." % (summary["batches"], summary["batches"])
    return (
        "%s prior HELD rate: %s (%d of %d batches); mean request - random = %s; "
        "mean request - no-repeat = %s; %s%s"
        % (
            name,
            summary["prior_held_rate"],
            summary["meeting_count"],
            summary["batches"],
            summary["mean_request_minus_random"],
            summary["mean_request_minus_no_repeat"],
            summary["caveat"],
            extra,
        )
    )


def build():
    seeds = sim.locked_seeds()
    res = sim.evaluate(seeds)
    fr = res["fractions"]
    h1 = sim.h1_block(fr)
    copy_diff = fr["random-copy"] - fr["random"]
    san = sanity(seeds)
    san["random_copy_difference"] = {
        "random_copy_minus_random": sim.frac_text(copy_diff),
        "ok": copy_diff == 0,
    }
    cal = sim.prior_set(sim.CALIBRATION_LABEL)
    aud = sim.prior_set(sim.AUDIT_LABEL)
    diffs = {
        "request_minus_random": sim.frac_text(fr["request"] - fr["random"]),
        "request_minus_no_repeat": sim.frac_text(fr["request"] - fr["no-repeat"]),
        "request_minus_random_2": sim.frac_text(fr["request"] - fr["random-2"]),
    }
    results = {
        "experiment": "mb-forum-request-slots",
        "paper": "arXiv 2612.45269",
        "locked_seeds": len(seeds),
        "agents_per_seed": sim.N_AGENTS,
        "total_agents": res["total_agents"],
        "arms": {
            arm: {
                "complete_agents": res["counts"][arm],
                "total_agents": res["total_agents"],
                "fraction": sim.frac_text(fr[arm]),
            }
            for arm in list(sim.ARMS) + ["random-copy"]
        },
        "differences": diffs,
        "h1": h1,
        "controls_note": "no-repeat, random-2 and random-copy are controls, not hypotheses.",
        "prior": {
            "calibration": cal["summary"],
            "audit": aud["summary"],
        },
        "sanity": san,
    }
    return results, cal, aud, day_row(h1)


def results_md(results):
    h1 = results["h1"]
    lines = []
    lines.append("# RESULTS: mb-forum-request-slots")
    lines.append("")
    lines.append("Locked evaluation: %d seeds, %d agents per seed, %d agents in total." % (
        results["locked_seeds"], results["agents_per_seed"], results["total_agents"]))
    lines.append("Metric: agents holding all 4 needed facts after round 16.")
    lines.append("")
    lines.append("| arm | complete agents | total agents | fraction |")
    lines.append("|---|---|---|---|")
    for arm in list(sim.ARMS) + ["random-copy"]:
        a = results["arms"][arm]
        lines.append("| %s | %d | %d | %s |" % (arm, a["complete_agents"], a["total_agents"], a["fraction"]))
    lines.append("")
    d = results["differences"]
    lines.append("- request - random = %s" % d["request_minus_random"])
    lines.append("- request - no-repeat = %s" % d["request_minus_no_repeat"])
    lines.append("- request - random-2 = %s" % d["request_minus_random_2"])
    lines.append("")
    lines.append(
        "H1 outcome: %s. Rule: request - random >= 1/5. Observed request - random = %s. "
        "Beside it: request - no-repeat = %s. Caveat: %s"
        % (h1["outcome"], h1["request_minus_random"], h1["request_minus_no_repeat"], h1["caveat"])
    )
    lines.append("")
    lines.append(results["controls_note"])
    lines.append("")
    lines.append("## Prior rates recorded before the locked run")
    lines.append("")
    lines.append(prior_line("Calibration", results["prior"]["calibration"]))
    lines.append("")
    lines.append(prior_line("Audit", results["prior"]["audit"]))
    lines.append("")
    lines.append("## Sanity checks (separate from the hypothesis)")
    lines.append("")
    s = results["sanity"]
    r = s["deterministic_replay"]
    lines.append("- Deterministic replay from the same seed: %d traced runs compared, %d mismatches. ok=%s" % (
        r["runs_compared"], r["mismatches"], r["ok"]))
    c = s["random_copy_difference"]
    lines.append("- Second copy of random with identical seeds: random-copy - random = %s. ok=%s" % (
        c["random_copy_minus_random"], c["ok"]))
    sl = s["slot_capacity"]
    lines.append(
        "- Slot capacity: %d rounds observed, max slots in a round = %d, rounds over 3 slots = %d, "
        "max fact posts in a request round = %d, request rounds over 2 fact posts = %d. ok=%s"
        % (sl["rounds_observed"], sl["max_slots_in_a_round"], sl["rounds_over_3_slots"],
           sl["max_fact_posts_in_request_round"], sl["request_rounds_over_2_fact_posts"], sl["ok"])
    )
    n = s["no_fact_lost"]
    lines.append("- No agent loses a fact: violations = %d, checked on per-round knowledge snapshots and posted facts. ok=%s" % (
        n["violations"], n["ok"]))
    st = s["identical_start"]
    lines.append("- All arms start from identical facts, needs and listening draws: mismatches = %d. ok=%s" % (
        st["mismatches"], st["ok"]))
    lines.append("")
    lines.append("Disclosure: the parameters and the 1/5 threshold were chosen after exploratory runs, so this is a replication on fresh seeds rather than an independent test.")
    lines.append("")
    lines.append("Implementation complete, not self-verified.")
    lines.append("")
    return "\n".join(lines)


def readme_md(results):
    h1 = results["h1"]
    lines = []
    lines.append("# mb-forum-request-slots")
    lines.append("")
    lines.append("Clean-room stdlib toy loosely inspired by [arXiv 2612.45269](https://arxiv.org/abs/2612.45269), Decorum: Rule Evolution in Multi-Agent Forums. Idea only. The paper's repository has no licence and its code was not read or copied. This toy tests one fixed hand-written rule; it does not evolve rules and does not reproduce the paper's results. Zero model calls.")
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append("With three message slots per round, does reserving one slot for a request raise the share of agents that hold all four facts they need, compared with random broadcast, and how does that compare with a simpler no-repeat rule that uses no requests?")
    lines.append("")
    lines.append("## Result")
    lines.append("")
    lines.append("| arm | complete agents | fraction |")
    lines.append("|---|---|---|")
    for arm in list(sim.ARMS) + ["random-copy"]:
        a = results["arms"][arm]
        lines.append("| %s | %d/%d | %s |" % (arm, a["complete_agents"], a["total_agents"], a["fraction"]))
    lines.append("")
    d = results["differences"]
    lines.append("- request - random = %s" % d["request_minus_random"])
    lines.append("- request - no-repeat = %s" % d["request_minus_no_repeat"])
    lines.append("- request - random-2 = %s" % d["request_minus_random_2"])
    lines.append("")
    lines.append(
        "H1 outcome: %s (request - random = %s, bar 1/5). Beside it: request - no-repeat = %s. Caveat: %s"
        % (h1["outcome"], h1["request_minus_random"], h1["request_minus_no_repeat"], h1["caveat"])
    )
    lines.append("")
    lines.append(prior_line("Calibration", results["prior"]["calibration"]))
    lines.append("")
    lines.append(prior_line("Audit", results["prior"]["audit"]))
    lines.append("")
    lines.append("## Disclosures")
    lines.append("")
    lines.append("- The parameters and the 1/5 threshold were chosen after exploratory runs, so this is a replication on fresh seeds rather than an independent test.")
    lines.append("- This toy tests one fixed hand-written rule; it does not evolve rules and does not reproduce the paper's results.")
    lines.append("- Controls (no-repeat, random-2, and a second copy of random) are reported separately and are not hypotheses.")
    lines.append("- Details fixed before the run are in PREREG.md. Sanity checks are listed in RESULTS.md.")
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("    python3 -I -B run.py --out NEW_EMPTY_FOLDER")
    lines.append("    python3 -I -B -m unittest")
    lines.append("    python3 -I -B commit_order_check.py")
    lines.append("")
    lines.append("Implementation complete, not self-verified.")
    lines.append("")
    return "\n".join(lines)


def dump_json(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def write_outputs(out):
    results, cal, aud, row = build()
    files = {
        "results.json": dump_json(results),
        "RESULTS.md": results_md(results),
        "calibration.json": dump_json(cal),
        "audit.json": dump_json(aud),
        "README.md": readme_md(results),
    }
    os.makedirs(out, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return results


def main(argv):
    out, code = check_out(argv)
    if code is not None:
        return code
    write_outputs(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
