#!/usr/bin/env python3
"""oracle: an independent from-scratch reference for rulebook_gate.

It shares no code with rulebook_gate.py. For every event it replays the
whole prefix of the event log from the starting book, recomputes the live
set from scratch, and enumerates every spike window start. It only judges
input that is already valid (it has no DENY path).

Usage: python3 -B oracle.py <case.json> <rules.json> <events.json>
"""
import json
import sys
import unicodedata

SPECIAL = {"\n": "\\n", "\r": "\\r", "\t": "\\t", "\\": "\\\\"}


def show(text):
    parts = []
    for ch in text:
        if ch in SPECIAL:
            parts.append(SPECIAL[ch])
            continue
        major = unicodedata.category(ch)[0]
        if ch == " " or major not in ("C", "Z"):
            parts.append(ch)
            continue
        n = ord(ch)
        width = 2 if n <= 255 else (4 if n <= 65535 else 8)
        letter = {2: "x", 4: "u", 8: "U"}[width]
        parts.append("\\" + letter + format(n, "0%dx" % width))
    return "".join(parts)


def alive(rec, day, sunset):
    """rec = [owner, scope, key, directive, created, last, retired]."""
    if day < rec[4]:
        return False
    if rec[6] is not None and day >= rec[6]:
        return False
    return day - rec[5] <= sunset


def replay(case, rules, evs, upto):
    sunset = case["sunset_days"]
    st = {}
    for r in rules:
        last = r["renewed_day"] if "renewed_day" in r else r["created_day"]
        st[r["id"]] = [r["owner"], r["scope"], r["key"], r["directive"],
                       r["created_day"], last, r.get("retired_day")]
    for e in evs[:upto]:
        rid = e["rule_id"]
        if e["op"] == "create":
            st[rid] = [e["agent"], e["scope"], e["key"], e["directive"],
                       e["day"], e["day"], None]
        elif e["op"] == "renew" and alive(st[rid], e["day"], sunset):
            st[rid][5] = e["day"]
        elif e["op"] == "retire" and alive(st[rid], e["day"], sunset):
            st[rid][6] = e["day"]
    return st


def incompatible(x, y):
    pair = {x, y}
    if pair == {"require", "forbid"}:
        return True
    if x[:4] == "set:" and y[:4] == "set:":
        return x[4:] != y[4:]
    return False


def ratio_text(n, d):
    a, b = abs(n), d
    while b:
        a, b = b, a % b
    g = a if a else 1
    n2, d2 = n // g, d // g
    return str(n2) if d2 == 1 else "%d/%d" % (n2, d2)


def pct_text(n, d):
    scaled_num = abs(n) * 1000
    whole, rest = divmod(scaled_num, d)
    if 2 * rest >= d:
        whole += 1
    neg = n < 0 and whole != 0
    return ("-" if neg else "") + str(whole // 10) + "." + str(whole % 10) + "%"


def judge(case, rules_doc, events_doc):
    """Return (exit_code, stdout_text) for valid input."""
    rules = rules_doc["rules"]
    evs = sorted(events_doc["events"], key=lambda e: (e["day"], e["seq"]))
    S = case["sunset_days"]
    out = []

    def note(e, code, sev, detail):
        out.append(((e["day"], e["seq"], code, detail), sev))

    for i, e in enumerate(evs):
        d, ag, op, rid = e["day"], e["agent"], e["op"], e["rule_id"]
        has_spent = "actions_spent" in e
        head = "agent=" + show(ag) + " op=" + op + " rule=" + show(rid)
        before = replay(case, rules, evs, i)
        after = replay(case, rules, evs, i + 1)
        if not has_spent:
            note(e, "unmeasured", case["on_unmeasured"], head)
        if op == "create":
            need = case["create_cost_actions"]
            if has_spent and e["actions_spent"] < need:
                note(e, "cost_short", "ESCALATE", head + " spent=%d cost=%d shortfall=%d"
                     % (e["actions_spent"], need, need - e["actions_spent"]))
            W = case["window_days"]
            best = 0
            for start in range(d - W + 1, d + 1):
                n = 0
                for x in evs[:i + 1]:
                    if x["op"] == "create" and x["agent"] == ag and start <= x["day"] < start + W:
                        n += 1
                best = max(best, n)
            lim = case["max_creates_per_agent"]
            if best > lim:
                note(e, "creation_spike", "ESCALATE", "agent=%s count=%d limit=%d diff=%d window=%d"
                     % (show(ag), best, lim, best - lim, W))
        else:
            rec = before[rid]
            if not alive(rec, d, S):
                if rec[6] is not None and rec[6] <= d:
                    why = "retired"
                elif d < rec[4]:
                    why = "not_created"
                else:
                    why = "expired"
                note(e, "zombie_rule", case["on_zombie"], head + " state=" + why)
            if op == "renew" and has_spent and e["actions_spent"] < case["renew_cost_actions"]:
                need = case["renew_cost_actions"]
                note(e, "cost_short", "ESCALATE", head + " spent=%d cost=%d shortfall=%d"
                     % (e["actions_spent"], need, need - e["actions_spent"]))
        if has_spent:
            tot = 0
            for x in evs[:i + 1]:
                if x["agent"] == ag and x["day"] == d and "actions_spent" in x:
                    tot += x["actions_spent"]
            lim = case["actions_per_agent_day"]
            if tot > lim:
                note(e, "budget_breach", "ESCALATE", "agent=%s total=%d limit=%d excess=%d"
                     % (show(ag), tot, lim, tot - lim))
        live = sorted(k for k, rec in after.items() if alive(rec, d, S))
        for a in sorted(set(after[k][0] for k in live)):
            n = len([k for k in live if after[k][0] == a])
            if n > case["quota_per_agent"]:
                note(e, "quota_breach", "ESCALATE", "agent=%s owned=%d quota=%d diff=%d"
                     % (show(a), n, case["quota_per_agent"], n - case["quota_per_agent"]))
        if len(live) > case["book_cap"]:
            note(e, "book_over_cap", "ESCALATE", "live=%d cap=%d diff=%d"
                 % (len(live), case["book_cap"], len(live) - case["book_cap"]))
        for a_i, a in enumerate(live):
            for b in live[a_i + 1:]:
                ra, rb = after[a], after[b]
                if (ra[1], ra[2]) == (rb[1], rb[2]) and incompatible(ra[3], rb[3]):
                    note(e, "conflict", "ESCALATE", "r1=%s r2=%s scope=%s key=%s"
                         % (show(a), show(b), show(ra[1]), show(ra[2])))

    start_book = replay(case, rules, evs, 0)
    final = replay(case, rules, evs, len(evs))
    A = case["as_of_day"]
    day0 = len([k for k in start_book if alive(start_book[k], 0, S)])
    at = len([k for k in final if alive(final[k], A, S)])
    gone = len([k for k, r in final.items()
                if not alive(r, A, S) and r[4] <= A and not (r[6] is not None and r[6] <= A)])
    made = len([e for e in evs if e["op"] == "create"])
    ret = 0
    for i, e in enumerate(evs):
        if e["op"] == "retire" and alive(replay(case, rules, evs, i)[e["rule_id"]], e["day"], S):
            ret += 1
    # rule_day_evals: the spec's count of live-state checks.
    evals = len(rules) + len(final)
    for i, e in enumerate(evs):
        evals += len(replay(case, rules, evs, i + 1)) + (0 if e["op"] == "create" else 1)
    out.sort(key=lambda t: t[0])
    lines = ["FINDING day=%d seq=%d severity=%s code=%s %s" % (k[0], k[1], sev, k[2], k[3])
             for k, sev in out]
    lines.append(
        "METRICS day0_live=%d as_of_live=%d creates=%d retires=%d expiries=%d net_growth=%s "
        "net_growth_pct=%s retire_create_ratio=%s rule_day_evals=%d" % (
            day0, at, made, ret, gone,
            ratio_text(at - day0, day0) if day0 else "n/a",
            pct_text(at - day0, day0) if day0 else "n/a",
            ratio_text(ret, made) if made else "n/a", evals))
    if not out:
        return 0, "\n".join(lines + ["HEALTHY findings=0"]) + "\n"
    worst = "ESCALATE" if "ESCALATE" in [sev for _, sev in out] else "HOLD"
    lines.append("%s %s findings=%d" % (worst, out[0][0][2], len(out)))
    return 1, "\n".join(lines) + "\n"


def main(argv):
    docs = []
    for p in argv[1:4]:
        with open(p, encoding="utf-8") as fh:
            docs.append(json.load(fh))
    code, text = judge(docs[0], docs[1], docs[2])
    sys.stdout.buffer.write(text.encode("utf-8"))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
