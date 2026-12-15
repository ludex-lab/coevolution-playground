#!/usr/bin/env python3
"""demo: fixture verdicts, findings and metrics, then a 20-day live-count table.

Usage: python3 -B demo.py   (output is pinned in transcript.md)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rulebook_gate  # noqa: E402

FX_DIR = "fixtures"  # relative: main() changes into this folder
NAMES = ("case.json", "rules.json", "events.json")


def fixture_section(out):
    out.append("## Fixtures")
    out.append("")
    for name in sorted(n for n in os.listdir(FX_DIR) if n != "deny"):
        d = os.path.join(FX_DIR, name)
        code, text, err = rulebook_gate.run_paths([os.path.join(d, n) for n in NAMES])
        out.append("### %s (exit %d)" % (name, code))
        out.append("```")
        out.extend(text.splitlines())
        out.append("```")
        out.append("")
    out.append("## DENY fixtures")
    out.append("")
    out.append("```")
    deny_dir = os.path.join(FX_DIR, "deny")
    for name in sorted(os.listdir(deny_dir)):
        d = os.path.join(deny_dir, name)
        code, text, err = rulebook_gate.run_paths([os.path.join(d, n) for n in NAMES])
        out.append("%-22s exit=%d stdout_bytes=%d %s" % (name, code, len(text), err.rstrip("\n")))
    out.append("```")
    out.append("")


def scripted(days, upto):
    events = []
    seq = 0
    for d in range(1, days + 1):
        if d > upto:
            break
        for k in (1, 2):
            agent = "a%d" % ((d + k - 2) % 5 + 1)
            rid = "d%02d-%d" % (d, k)
            seq += 1
            events.append({"day": d, "seq": seq, "agent": agent, "op": "create", "rule_id": rid,
                           "actions_spent": 3, "scope": "desk", "key": rid, "directive": "require"})
        if d >= 4:
            old = "d%02d-1" % (d - 3)
            seq += 1
            events.append({"day": d, "seq": seq, "agent": "a%d" % ((d - 4) % 5 + 1), "op": "renew",
                           "rule_id": old, "actions_spent": 1})
    return events


def case_for(governed, as_of):
    c = {"agents": ["a1", "a2", "a3", "a4", "a5"], "days": 20, "as_of_day": as_of,
         "sunset_days": 7, "quota_per_agent": 3, "book_cap": 8, "window_days": 5,
         "max_creates_per_agent": 3, "create_cost_actions": 3, "renew_cost_actions": 1,
         "actions_per_agent_day": 9, "on_zombie": "HOLD", "on_unmeasured": "HOLD"}
    if not governed:
        c.update(sunset_days=60, quota_per_agent=64, book_cap=64, max_creates_per_agent=64)
    return c


def metric(text, key):
    for line in text.splitlines():
        if line.startswith("METRICS "):
            for part in line.split()[1:]:
                k, v = part.split("=", 1)
                if k == key:
                    return v
    return "?"


def table_section(out):
    out.append("## Control vs governed (scripted stream, 20 days)")
    out.append("")
    out.append("Same scripted stream both times: 2 creates a day, and from day 4 one renewal")
    out.append("of the first rule made 3 days earlier. Control: sunset 60, quota 64, cap 64.")
    out.append("Governed: sunset 7, quota 3, cap 8, spike 3 per 5 days, costs 3/1, budget 9.")
    out.append("The gate only reports; it does not remove rules. Live counts differ only")
    out.append("because rules past their sunset are no longer live.")
    out.append("")
    out.append("| day | control_live | governed_live | governed_findings |")
    out.append("|---:|---:|---:|---:|")
    for d in range(1, 21):
        row = [str(d)]
        for governed in (False, True):
            code, text, err = rulebook_gate.run_objects(case_for(governed, d), {"rules": []},
                                                        {"events": scripted(20, d)})
            row.append(metric(text, "as_of_live"))
            if governed:
                row.append(str(sum(1 for ln in text.splitlines() if ln.startswith("FINDING "))))
        out.append("| " + " | ".join(row) + " |")
    out.append("")
    code, text, err = rulebook_gate.run_objects(case_for(True, 20), {"rules": []}, {"events": scripted(20, 20)})
    by_code = {}
    for ln in text.splitlines():
        if ln.startswith("FINDING "):
            c = ln.split(" code=")[1].split(" ")[0]
            by_code[c] = by_code.get(c, 0) + 1
    out.append("Governed findings by code at day 20: " +
               ", ".join("%s=%d" % (c, by_code[c]) for c in sorted(by_code)))
    out.append("Governed verdict at day 20: " + text.splitlines()[-1])
    out.append("")


def main():
    os.chdir(HERE)
    out = ["# w50-rule-sunset-quota demo transcript", ""]
    fixture_section(out)
    table_section(out)
    sys.stdout.buffer.write(("\n".join(out)).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
