"""Demo: the same SYNTHETIC runs graded two ways. Deterministic; stdout equals transcript.md."""

import io
import os

import stopped as G

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = G.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def section(title):
    print("")
    print("## " + title)


def show(*argv):
    code, out, err = run(*argv)
    print("$ stopped.py " + " ".join(argv))
    for line in (out + err).splitlines():
        print(line)
    print("exit=%d" % code)


def main():
    os.chdir(HERE)
    print("# w47-stopped-state-vs-completion-only: demo (SYNTHETIC traces, invented agents, no network)")

    section("1. Plant: lark submits early, moss rarely submits but leaves passing code")
    show("score", "fixtures/plant/traces.json", "fixtures/plant/expected.json")

    section("2. Control: both agents mostly submit; no flip at any k")
    show("score", "fixtures/control/traces.json", "fixtures/control/expected.json")

    section("3. A declared table with one wrong count exits 1")
    show("score", "fixtures/plant/traces.json", "fixtures/plant/expected_wrong_count.json")

    section("4. Boundary (agent kite)")
    kite = G.load_traces("fixtures/boundary/traces.json")["kite"]
    for task, k in (("b01", 11), ("b01", 12), ("b02", 12), ("b02", 13)):
        print("completion_only(k=%d) %s (submit at step %d): %s" % (
            k, task, len(kite[task]), "solved" if G.completion_only(kite[task], k) else "not solved"))
    for task, k in (("b03", 100), ("b04", 3), ("b04", 100)):
        print("stopped_state(k=%d) %s (last step %d, read at step %d): %s" % (
            k, task, len(kite[task]), min(k, len(kite[task])), "pass" if G.stopped_state(kite[task], k) else "fail"))

    section("5. Invariant completion_only(k) <= stopped_state(k), k = 1..70")
    for name in ("plant", "control", "boundary"):
        agents = G.load_traces("fixtures/%s/traces.json" % name)
        worst = max(G.score_at(agents, k)["completion_only"][a] - G.score_at(agents, k)["stopped_state"][a]
                    for k in range(1, 71) for a in agents)
        print("%-8s holds (largest completion_only - stopped_state = %d)" % (name, worst))
    show("score", "fixtures/violation/traces_changed_after_submit.json", "fixtures/plant/expected.json")

    section("6. Read-off at k=30 vs runs that really stopped at k=30")
    show("readoff", "fixtures/plant/traces.json", "fixtures/readoff/real_k30.json")
    show("readoff", "fixtures/plant/traces.json", "fixtures/readoff/real_k30_tolerance3.json")
    show("readoff", "fixtures/plant/traces.json", "fixtures/readoff/real_k30_same.json")

    section("7. DENY examples")
    for name in ("missing_input__traces", "bad_json__truncated", "unknown_key__record", "frozen_violated__second_submit_passes"):
        d = os.path.join("fixtures", "deny", name)
        argv = ["score", os.path.join(d, "traces.json"), os.path.join(d, "expected.json")]
        code, out, err = run(*argv)
        print("%s: exit=%d stdout_bytes=%d %s" % (name, code, len(out), err.rstrip("\n")))


if __name__ == "__main__":
    main()
