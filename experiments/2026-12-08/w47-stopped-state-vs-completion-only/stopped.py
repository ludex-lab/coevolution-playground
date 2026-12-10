"""Stopped-state vs completion-only scoring over the same synthetic run traces (stdlib only, offline).

Two subcommands, both file in / file out:

  python3 -B stopped.py score TRACES.json EXPECTED.json
      For every k in EXPECTED.json: both scores per agent, the winner under each scorer and a status
      (WINNER_FLIP, SAME or TIE), then a row-by-row comparison with the declared table.
      Exit 0 when every declared row equals the observed one, 1 on any mismatch.

  python3 -B stopped.py readoff LONG.json REAL.json
      Reads stopped_state(k) off the long traces and compares it, task by task, with the outcome of
      the separately supplied traces that really stopped at k. Exit 0 when the number of differing
      tasks is within tolerance_tasks (default 0), 1 when it is above (READ_OFF_DIVERGES).

Malformed input: exit 2, empty stdout, exactly one stderr line "DENY <code>: <detail>".
"""

import json
import signal
import sys

TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
MAX_BYTES = 131072
RECORD_KEYS = ("step", "workspace_passes", "submitted")
TRACE_KEYS = ("synthetic", "note", "agents")
EXPECTED_KEYS = ("synthetic", "note", "rows")
ROW_KEYS = ("k", "completion_only", "stopped_state", "status")
REAL_KEYS = ("synthetic", "note", "k", "tolerance_tasks", "agents")
STATUSES = ("WINNER_FLIP", "SAME", "TIE")
TIE = "TIE"


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = " ".join(str(detail).split())


def _no_dupes(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("bad_json", "duplicate key %r" % key)
        out[key] = value
    return out


def _no_constant(name):
    raise Deny("bad_json", "constant %s is not accepted" % name)


def load_json(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("missing_input", "cannot read %s" % path)
    if len(raw) > MAX_BYTES:
        raise Deny("oversized", "%s is over %d bytes" % (path, MAX_BYTES))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % path)
    try:
        return json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except json.JSONDecodeError as exc:
        raise Deny("bad_json", "%s is not valid JSON (line %d, column %d)" % (path, exc.lineno, exc.colno))


def check_keys(obj, required, optional, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for key in obj:
        if key not in required and key not in optional:
            raise Deny("unknown_key", "%s has unknown key %r" % (where, key))
    for key in required:
        if key not in obj:
            raise Deny("missing_key", "%s lacks key %r" % (where, key))


def check_header(doc, keys, where):
    check_keys(doc, keys, (), where)
    if doc["synthetic"] is not True:
        raise Deny("bad_type", "%s: synthetic must be true" % where)
    if type(doc["note"]) is not str:
        raise Deny("bad_type", "%s: note must be a string" % where)


def check_name(name, where):
    if not name or not name.isascii() or not all(c.isalnum() or c in "-_" for c in name):
        raise Deny("bad_value", "%s: name %r must be ASCII letters, digits, - or _" % (where, name))


def check_records(records, where):
    """Steps run 1..n with no gap; after the first submit the workspace is frozen."""
    if type(records) is not list or not records:
        raise Deny("bad_type", "%s must be a non-empty list of records" % where)
    frozen = None
    for index, rec in enumerate(records):
        check_keys(rec, RECORD_KEYS, (), "%s record %d" % (where, index + 1))
        if type(rec["step"]) is not int:
            raise Deny("bad_type", "%s record %d: step must be an integer" % (where, index + 1))
        if type(rec["workspace_passes"]) is not bool or type(rec["submitted"]) is not bool:
            raise Deny("bad_type", "%s record %d: workspace_passes and submitted must be booleans" % (where, index + 1))
        if rec["step"] != index + 1:
            raise Deny("bad_step", "%s: record %d has step %d (steps must run 1..n)" % (where, index + 1, rec["step"]))
        if frozen is not None and rec["workspace_passes"] != frozen:
            raise Deny("frozen_violated", "%s: workspace changes at step %d after a submit" % (where, rec["step"]))
        if rec["submitted"] and frozen is None:
            frozen = rec["workspace_passes"]


def check_agents(agents, where):
    if type(agents) is not dict or not agents:
        raise Deny("bad_type", "%s: agents must be a non-empty object" % where)
    tasks = None
    for agent in sorted(agents):
        check_name(agent, where)
        runs = agents[agent]
        if type(runs) is not dict or not runs:
            raise Deny("bad_type", "%s: agent %s must map task ids to records" % (where, agent))
        if tasks is None:
            tasks = sorted(runs)
        if sorted(runs) != tasks:
            raise Deny("task_mismatch", "%s: agent %s does not have the same task ids" % (where, agent))
        for task in sorted(runs):
            check_name(task, where)
            check_records(runs[task], "%s %s/%s" % (where, agent, task))
    return agents


def check_k(k, where):
    if type(k) is not int or k < 1:
        raise Deny("bad_k", "%s: k must be an integer >= 1" % where)
    return k


def load_traces(path):
    doc = load_json(path)
    check_header(doc, TRACE_KEYS, "traces")
    return check_agents(doc["agents"], "traces")


def load_expected(path, agents):
    doc = load_json(path)
    check_header(doc, EXPECTED_KEYS, "expected")
    rows = doc["rows"]
    if type(rows) is not list or not rows:
        raise Deny("bad_type", "expected: rows must be a non-empty list")
    seen = set()
    for i, row in enumerate(rows):
        where = "expected row %d" % (i + 1)
        check_keys(row, ROW_KEYS, (), where)
        check_k(row["k"], where)
        if row["k"] in seen:
            raise Deny("bad_k", "%s: k %d repeats" % (where, row["k"]))
        seen.add(row["k"])
        for scorer in ("completion_only", "stopped_state"):
            table = row[scorer]
            if type(table) is not dict:
                raise Deny("bad_type", "%s: %s must be an object" % (where, scorer))
            if sorted(table) != sorted(agents):
                raise Deny("agent_mismatch", "%s: %s names other agents than the traces" % (where, scorer))
            for agent in table:
                if type(table[agent]) is not int or table[agent] < 0:
                    raise Deny("bad_type", "%s: %s count for %s must be an integer >= 0" % (where, scorer, agent))
        if row["status"] not in STATUSES:
            raise Deny("bad_value", "%s: status must be one of %s" % (where, ", ".join(STATUSES)))
    return rows


def load_real(path, agents):
    doc = load_json(path)
    check_keys(doc, ("synthetic", "note", "k", "agents"), ("tolerance_tasks",), "real")
    if doc["synthetic"] is not True or type(doc["note"]) is not str:
        raise Deny("bad_type", "real: synthetic must be true and note a string")
    k = check_k(doc["k"], "real")
    tolerance = doc.get("tolerance_tasks", 0)
    if type(tolerance) is not int or tolerance < 0:
        raise Deny("bad_value", "real: tolerance_tasks must be an integer >= 0")
    real = check_agents(doc["agents"], "real")
    if sorted(real) != sorted(agents):
        raise Deny("agent_mismatch", "real: agents differ from the long traces")
    for agent in sorted(real):
        if sorted(real[agent]) != sorted(agents[agent]):
            raise Deny("task_mismatch", "real: agent %s task ids differ from the long traces" % agent)
        for task in sorted(real[agent]):
            if len(real[agent][task]) > k:
                raise Deny("bad_step", "real: %s/%s runs past the stop at k=%d" % (agent, task, k))
    return k, tolerance, real


def completion_only(records, k):
    """Solved iff there is a submit with a passing workspace at a step <= k."""
    for rec in records:
        if rec["step"] <= k and rec["submitted"] and rec["workspace_passes"]:
            return True
    return False


def stopped_state(records, k):
    """Solved iff the workspace passes at the record for step min(k, last_step)."""
    at = min(k, records[-1]["step"])
    return records[at - 1]["workspace_passes"]


def winner(scores):
    best = max(scores.values())
    top = sorted(a for a in scores if scores[a] == best)
    if len(top) > 1:
        return TIE
    return top[0]


def flip_status(win_c, win_s):
    if win_c == TIE or win_s == TIE:
        return TIE
    if win_c != win_s:
        return "WINNER_FLIP"
    return "SAME"


def score_at(agents, k):
    comp = {a: sum(1 for t in agents[a] if completion_only(agents[a][t], k)) for a in agents}
    stop = {a: sum(1 for t in agents[a] if stopped_state(agents[a][t], k)) for a in agents}
    for a in sorted(agents):
        if comp[a] > stop[a]:
            raise Deny("invariant_violated", "agent %s: completion_only %d > stopped_state %d at k=%d" % (a, comp[a], stop[a], k))
    win_c, win_s = winner(comp), winner(stop)
    return {"k": k, "completion_only": comp, "stopped_state": stop,
            "winner_c": win_c, "winner_s": win_s, "status": flip_status(win_c, win_s)}


def _table(scores):
    return " ".join("%s=%d" % (a, scores[a]) for a in sorted(scores))


def render_score(r):
    return "k=%d completion_only %s winner=%s | stopped_state %s winner=%s | %s" % (
        r["k"], _table(r["completion_only"]), r["winner_c"], _table(r["stopped_state"]), r["winner_s"], r["status"])


def compare(rows, agents):
    lines, mismatches = [], 0
    for row in rows:
        obs = score_at(agents, row["k"])
        lines.append(render_score(obs))
        diffs = [f for f in ("completion_only", "stopped_state", "status") if obs[f] != row[f]]
        if diffs:
            mismatches += 1
            lines.append("  MISMATCH k=%d: %s not as declared" % (row["k"], ", ".join(diffs)))
    if mismatches:
        lines.append("result=MISMATCH (%d of %d rows differ)" % (mismatches, len(rows)))
        return lines, 1
    lines.append("result=MATCH (%d of %d rows equal the declared table)" % (len(rows), len(rows)))
    return lines, 0


def read_off(agents, real, k, tolerance):
    flagged = []
    for agent in sorted(agents):
        for task in sorted(agents[agent]):
            got = stopped_state(agents[agent][task], k)
            want = stopped_state(real[agent][task], k)
            if got != want:
                flagged.append((agent, task, got, want))
    return flagged


def render_read_off(flagged, k, tolerance):
    lines = ["flag %s/%s read_off=%s real_stop=%s" % (a, t, "pass" if g else "fail", "pass" if w else "fail")
             for a, t, g, w in flagged]
    if not flagged:
        verdict, code = "READ_OFF_MATCHES", 0
    elif len(flagged) > tolerance:
        verdict, code = "READ_OFF_DIVERGES", 1
    else:
        verdict, code = "READ_OFF_WITHIN_TOLERANCE", 0
    lines.append("readoff k=%d tolerance_tasks=%d flagged=%d verdict=%s" % (k, tolerance, len(flagged), verdict))
    return lines, code


def run(argv):
    if len(argv) != 3 or argv[0] not in ("score", "readoff"):
        raise Deny("missing_input", "usage: stopped.py score TRACES EXPECTED | readoff LONG REAL")
    if argv[0] == "score":
        agents = load_traces(argv[1])
        rows = load_expected(argv[2], agents)
        return compare(rows, agents)
    agents = load_traces(argv[1])
    k, tolerance, real = load_real(argv[2], agents)
    return render_read_off(read_off(agents, real, k, tolerance), k, tolerance)


def _expire(signum, frame):
    raise Deny("timeout", "ran past %d seconds; on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"]))


def main(argv, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _expire)
        signal.alarm(TIMEOUT["seconds"])
    try:
        lines, code = run(argv)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
    for line in lines:
        out.write(line + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
