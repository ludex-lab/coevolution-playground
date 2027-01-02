"""Generate the preregistered evaluation output."""
import argparse
import json
import os
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import model as m

CAVEAT = "one hand-written duration/failure model; says nothing about real coding agents"
FOOTER = "Do not merge experiment PRs without Ork review."
EXPERIMENT = "mb-finish-vs-timed-restart"
PAPER = "https://arxiv.org/abs/2612.47484"
DISCLOSURE = (
    "R first ran an unpaired version, then paired; R ran 2–20 episodes per seed as sensitivity checks; "
    "R tried two other toys first; R's development result was finish 0.7875, restart 0.7250, "
    "diff 0.0625 (SE 0.0650). This is a fresh-seed run of R's design, not an independent test."
)
GENERATED = (
    "results.json",
    "RESULTS.md",
    "calibration.json",
    "audit.json",
    "README.md",
    "day-row.md",
)
BASE_FILES = (
    "PREREG.md",
    "model.py",
    "run.py",
    "finalize.py",
    "commit_order_check.py",
    "test_toy.py",
)


class Denial(ValueError):
    code = 2


def json_text(value):
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def validate_evidence(commit1, ls_remote):
    if not isinstance(commit1, str) or re.fullmatch(r"[0-9a-fA-F]{40}", commit1) is None:
        raise Denial("--commit1 must be 40 hexadecimal characters")
    if not isinstance(ls_remote, str):
        raise Denial("ls-remote output must be text")
    body = ls_remote[:-1] if ls_remote.endswith("\n") else ls_remote
    match = re.fullmatch(r"([0-9a-fA-F]{40})\trefs/heads/([^\s\x00-\x1f\x7f`]+)", body)
    if match is None:
        raise Denial("ls-remote output must be a single line <sha><TAB>refs/heads/<branch>")
    if match.group(1) != commit1:
        raise Denial("ls-remote sha differs from --commit1")


def inspect_path(value):
    if not isinstance(value, str) or value == "" or "\x00" in value:
        raise Denial("a nonempty path is required")
    full = value if os.path.isabs(value) else os.getcwd().rstrip("/") + "/" + value
    current = Path("/")
    for part in full.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise Denial("parent traversal in path is not accepted")
        current = current / part
        if current.is_symlink():
            raise Denial("symlink in path: " + str(current))
    return current


def within(child, parent):
    return child == parent or parent in child.parents


def validate_out(value, tool=None):
    if tool is None:
        tool = HERE
    if value is None:
        raise Denial("--out is required")
    out = inspect_path(value)
    tool = Path(tool)
    for candidate, base in ((out, tool.absolute()), (out.resolve(), tool.resolve())):
        if within(candidate, base) or within(base, candidate):
            raise Denial("--out must not be the tool folder, inside it or above it")
    if out.exists():
        if not out.is_dir():
            raise Denial("--out is an existing file")
        if any(out.iterdir()):
            raise Denial("--out is not empty")
    elif not out.parent.is_dir():
        raise Denial("the parent of --out does not exist")
    return out


def with_reference(data, single):
    result = dict(data)
    result["single_attempt_reference"] = single
    result["caveat"] = CAVEAT
    return result


def reference_text(single):
    return f"reference single_attempt success {single}; {CAVEAT}"


def h_line(summary, label="H1"):
    return (
        f"{label} {summary['verdict']}: finish {summary['rates']['finish']}, "
        f"timed_restart {summary['rates']['timed_restart']}, "
        f"mean paired difference finish − timed_restart {summary['mean_difference']} "
        f"(SE {summary['se']}); {reference_text(summary['rates']['single_attempt'])}"
    )


def prior(group):
    batches = []
    for i in range(m.PRIOR_BATCHES):
        summary = m.summarize(m.run_batch(m.derive_seeds(group, i)))
        batches.append(with_reference({"batch": i, "H1": summary["verdict"], **summary},
                                     summary["rates"]["single_attempt"]))
    count = len(batches)
    held = sum(b["verdict"] == "HELD" for b in batches)
    mean = sum((Fraction(b["mean_difference"]) for b in batches), Fraction(0)) / count
    rates = {
        arm: sum((Fraction(b["rates"][arm]) for b in batches), Fraction(0)) / count
        for arm in m.ARMS
    }
    data = with_reference({
        "group": group,
        "batch_count": count,
        "seeds_per_batch": m.N,
        "H1_held_batches": held,
        "H1_prior_held_rate": m.fs(Fraction(held, count)),
        "mean_difference": m.fs(mean),
        "mean_rates": {arm: m.fs(rates[arm]) for arm in m.ARMS},
    }, m.fs(rates["single_attempt"]))
    data["batches"] = batches
    return data


def prior_lines(data):
    first = data["batches"][0]
    group = data["group"]
    return [
        f"- primary block for {group}: " + h_line(first),
        (
            f"- {group}, {data['batch_count']} disjoint batches of 80: prior H1 HELD rate "
            f"{data['H1_held_batches']}/{data['batch_count']} = {data['H1_prior_held_rate']}; "
            f"mean paired difference {data['mean_difference']}; "
            f"mean finish {data['mean_rates']['finish']}; "
            f"mean timed_restart {data['mean_rates']['timed_restart']}; "
            + reference_text(data["single_attempt_reference"])
        ),
    ]


def sanity(episodes, locked_run=False):
    replay_bad = []
    null_diffs = []
    time_bad = []
    abandoned_bad = []
    alignment_bad = []
    abandoned_count = 0

    for e in episodes:
        seed = e["seed"]
        fresh = m.draw_attempts(seed, locked_run=locked_run)
        if [list(a) for a in fresh] != e["attempts"]:
            replay_bad.append(seed)
        for arm in m.ARMS:
            recorded = e["arms"][arm]
            again = m.simulate(arm, m.draw_attempts(seed, locked_run=locked_run))
            if again is recorded or again != recorded:
                replay_bad.append(seed)
            trace = recorded["trace"]
            total = sum(step["used"] for step in trace)
            running = m.BUDGET
            consistent = total == recorded["time_used"] and 0 <= total <= m.BUDGET
            for step in trace:
                if step["used"] < 1 or step["remaining_before"] != running:
                    consistent = False
                running -= step["used"]
                if step["remaining_after"] != running or running < 0:
                    consistent = False
            if not consistent:
                time_bad.append(seed)
            for step in trace:
                attempt = e["attempts"][step["attempt"]]
                if arm == "timed_restart" and attempt[1] > m.TIMER:
                    abandoned_count += 1
                    last = step is trace[-1]
                    if (
                        step["event"] != "abandoned"
                        or step["used"] != min(m.TIMER, step["remaining_before"])
                        or (last and recorded["success"] != 0)
                    ):
                        abandoned_bad.append(seed)
                elif step["event"] == "abandoned":
                    abandoned_bad.append(seed)

        copy_a = m.simulate("finish", m.draw_attempts(seed, locked_run=locked_run))
        copy_b = m.simulate("finish", m.draw_attempts(seed, locked_run=locked_run))
        if copy_a is copy_b:
            raise RuntimeError("control copies are the same object")
        null_diffs.append(copy_a["success"] - copy_b["success"])

        for arm in m.ARMS:
            for position, step in enumerate(e["arms"][arm]["trace"]):
                if step["attempt"] != position or step["input"] != list(fresh[position]):
                    alignment_bad.append(seed)

    manual_bad = []
    manual = []
    for name, sequence, expected in m.manual_cases():
        observed = {}
        for arm in m.ARMS:
            result = m.simulate(arm, tuple(sequence))
            observed[arm] = [result["success"], result["time_used"]]
            for step in result["trace"]:
                if step["event"] == "abandoned":
                    abandoned_count += 1
                    if step is result["trace"][-1] and result["success"]:
                        abandoned_bad.append(name)
        want = {arm: list(expected[arm]) for arm in m.ARMS}
        if observed != want:
            manual_bad.append(name)
        manual.append({"name": name, "expected": want, "observed": observed})

    null_total = sum(null_diffs)
    null_nonzero = sum(d != 0 for d in null_diffs)
    items = [
        ("deterministic replay", not replay_bad,
         f"newly generated sequences and reruns compared with {len(episodes)} recorded episodes; mismatches {len(replay_bad)}"),
        ("two copies of finish differ by exactly zero", null_total == 0 and null_nonzero == 0,
         f"two separate runs per seed; difference total {null_total}; nonzero differences {null_nonzero}"),
        ("total time used never exceeds 8 in any arm", not time_bad,
         f"all three arms inspected; violations {len(time_bad)}; maximum time used "
         f"{max((e['arms'][a]['time_used'] for e in episodes for a in m.ARMS), default=0)}"),
        ("an abandoned attempt never succeeds", not abandoned_bad and abandoned_count > 0,
         f"abandoned attempts inspected, including manual sequences: {abandoned_count}; violations {len(abandoned_bad)}"),
        ("manual sequences give the expected outcome in each arm", not manual_bad,
         f"{len(manual)} manual sequences across three arms; mismatches {len(manual_bad)}"),
        ("both arms read the same attempt sequence", not alignment_bad,
         f"every recorded trace input compared with a newly generated sequence for the same seed; mismatches {len(alignment_bad)}"),
    ]
    return {
        "checks": [
            {"name": name, "status": "OK" if ok else "FAILED", "detail": detail}
            for name, ok, detail in items
        ],
        "manual": manual,
    }


def day_row(summary):
    return (
        f"| `{EXPERIMENT}` | [arXiv 2612.47484]({PAPER}) | "
        + h_line(summary) + " |"
    )


def render(episodes, commit1, ls_remote, priors, locked_run=False, seed_source="locked", prereg=None):
    validate_evidence(commit1, ls_remote)
    summary = m.summarize(episodes)
    checks = sanity(episodes, locked_run=locked_run)
    if prereg is None:
        prereg = (HERE / "PREREG.md").read_bytes()
    priors_text = []
    for group in ("calibration", "audit"):
        priors_text.extend(prior_lines(priors[group]))

    hypothesis = with_reference({
        "statement": "mean paired difference finish − timed_restart > 0",
        "verdict": summary["verdict"],
        "mean_difference": summary["mean_difference"],
        "difference_sample_variance": summary["difference_sample_variance"],
        "mean_difference_variance": summary["mean_difference_variance"],
        "se": summary["se"],
        "finish_wins": summary["finish_wins"],
        "ties": summary["ties"],
        "finish_losses": summary["finish_losses"],
    }, summary["rates"]["single_attempt"])

    limits = (
        "There is no harness limit beyond the simulated time budget of 8 units per episode. "
        "The experiment runs in its original repository layout. "
        "Push order was verified with git ls-remote before the locked run, as recorded in the evidence. "
        "This program checks only the format and equality of that recorded evidence."
    )
    if seed_source != "locked":
        limits = (
            "This is a test-seed sample, not the locked run. "
            "There is no harness limit beyond the simulated time budget of 8 units per episode."
        )

    results = {
        "experiment": EXPERIMENT,
        "paper": PAPER,
        "seed_source": seed_source,
        "commit1": commit1,
        "ls_remote": ls_remote,
        "prereg_sha256": m.digest(prereg),
        "H1": hypothesis,
        "success_rates": summary["rates"],
        "success_counts": summary["success_counts"],
        "n": summary["n"],
        "prior": {
            group: {k: v for k, v in priors[group].items() if k != "batches"}
            for group in ("calibration", "audit")
        },
        "sanity": checks,
        "disclosure": DISCLOSURE,
        "harness_limits": limits,
        "episodes": episodes,
    }

    fence = "`" * 3
    evidence = (
        f"Commit 1: `{commit1}`\n\nRecorded git ls-remote output:\n\n"
        + fence + "text\n" + ls_remote
        + ("" if ls_remote.endswith("\n") else "\n")
        + fence + "\n"
    )

    table = [
        "| arm | successes | episodes | success rate |",
        "|---|---|---|---|",
    ]
    for arm in m.ARMS:
        table.append(
            f"| {arm} | {summary['success_counts'][arm]} | {summary['n']} | {summary['rates'][arm]} |"
        )

    rows = [
        "# Results: " + EXPERIMENT,
        "",
        h_line(summary) + ".",
        "",
        "## Preregistration evidence",
        "",
    ]
    text = "\n".join(rows) + "\n" + evidence + "\n"
    text += f"PREREG digest (SHA-256): `{m.digest(prereg)}`\n\n"
    text += f"Seed source: {seed_source}; one episode per seed.\n\n"
    text += "## Success rates\n\n" + "\n".join(table) + "\n\n"
    text += (
        "## Paired comparison\n\n"
        f"- Mean paired difference finish − timed_restart: {summary['mean_difference']}\n"
        f"- Sample variance of per-seed paired differences: {summary['difference_sample_variance']}\n"
        f"- Variance of the mean difference: {summary['mean_difference_variance']}\n"
        f"- Standard error: {summary['se']}\n"
        f"- Finish wins: {summary['finish_wins']}; ties: {summary['ties']}; finish losses: {summary['finish_losses']}\n\n"
    )
    text += "## Prior estimates\n\n" + "\n".join(priors_text) + "\n\n"
    text += "## Sanity checks\n\nThese checks are separate from the hypothesis.\n\n"
    for c in checks["checks"]:
        text += f"- {c['name']}: {c['status']} — {c['detail']}\n"
    text += "\n| manual sequence | finish (success, time) | timed_restart (success, time) | single_attempt (success, time) |\n"
    text += "|---|---|---|---|\n"
    for item in checks["manual"]:
        cells = []
        for arm in m.ARMS:
            value = item["observed"][arm]
            cells.append(f"{value[0]}, {value[1]}")
        text += f"| {item['name']} | " + " | ".join(cells) + " |\n"
    text += "\n## Disclosure\n\n" + DISCLOSURE + "\n\n"
    text += "## Harness limits\n\n" + limits + "\n"

    readme = (
        f"# {EXPERIMENT}\n\n"
        "This toy uses hand-written rules and does not reproduce the paper's results.\n\n"
        f"Idea source: [Same Agent, Same Task, Different Outcome: What Can a Harness Recover from Coding-Agent Run-to-Run Variance?]({PAPER}) "
        "(CC BY 4.0). Clean-room Python standard library only; zero model calls.\n\n"
        f"{h_line(summary)}.\n\n"
        "See [PREREG.md](PREREG.md), [RESULTS.md](RESULTS.md) and [results.json](results.json).\n\n"
        "## Prior estimates\n\n" + "\n".join(priors_text) + "\n\n"
        "## Disclosure\n\n" + DISCLOSURE + "\n\n"
        "## Commands\n\n"
        "Run from the experiment folder:\n\n"
        + fence + "sh\n"
        + "python3 -I -B -m unittest\n"
        + "python3 -I -B commit_order_check.py\n"
        + "sha256sum -c SHA256SUMS\n"
        + fence + "\n\n"
        + "Implementation complete, not self-verified.\n"
    )
    results = {**with_reference({}, summary["rates"]["single_attempt"]), **results}
    output = {
        "results.json": json_text(results),
        "RESULTS.md": text,
        "calibration.json": json_text(priors["calibration"]),
        "audit.json": json_text(priors["audit"]),
        "README.md": readme,
        "day-row.md": day_row(summary) + "\n",
    }
    return {name: content.encode("utf-8") for name, content in output.items()}


def build_locked(commit1, ls_remote):
    prereg = (HERE / "PREREG.md").read_bytes()
    priors = {group: prior(group) for group in ("calibration", "audit")}
    prereg_text = prereg.decode("utf-8").splitlines()
    for group in ("calibration", "audit"):
        for line in prior_lines(priors[group]):
            if line not in prereg_text:
                raise ValueError("prior estimate differs from PREREG.md")
    episodes = m.run_batch(m.locked_seeds(), locked_run=True)
    return render(episodes, commit1, ls_remote, priors, locked_run=True, prereg=prereg)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print("DENY: " + message, file=sys.stderr)
        raise SystemExit(2)


def main(argv=None):
    parser = Parser(description="Run the preregistered locked evaluation.", add_help=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--commit1", required=True)
    parser.add_argument("--ls-remote-file", required=True)
    args = parser.parse_args(argv)
    try:
        out = validate_out(args.out)
        try:
            ls_remote = Path(args.ls_remote_file).read_bytes().decode("utf-8")
        except (OSError, UnicodeError) as exc:
            raise Denial("cannot read ls-remote file") from exc
        validate_evidence(args.commit1, ls_remote)
        import commit_order_check
        prereg = (HERE / "PREREG.md").read_bytes()
        if m.digest(prereg) != commit_order_check.PREREG_SHA256:
            raise Denial("PREREG.md differs from its recorded digest")
    except Denial as exc:
        print("DENY: " + str(exc), file=sys.stderr)
        return 2

    output = build_locked(args.commit1, ls_remote)
    out.mkdir(exist_ok=True)
    for name, content in output.items():
        with open(out / name, "xb") as handle:
            handle.write(content)
    result = json.loads(output["results.json"])
    if any(c["status"] != "OK" for c in result["sanity"]["checks"]):
        print("A sanity check ended as FAILED.", file=sys.stderr)
        return 1
    print(h_line(m.summarize(result["episodes"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
