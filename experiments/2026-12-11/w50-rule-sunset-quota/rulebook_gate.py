#!/usr/bin/env python3
"""rulebook_gate: a stdlib gate over a toy rulebook event log.

Usage: python3 -B rulebook_gate.py <case.json> <rules.json> <events.json>

Exit 0 HEALTHY, exit 1 HOLD or ESCALATE, exit 2 DENY (malformed input only:
empty stdout, exactly one stderr line "DENY <code>: <detail>").
Every echoed input string is escaped so each output record is one line.
"""
import json
import sys
from fractions import Fraction

CAP_BYTES = 65536
MAX_AGENTS = 8
MAX_DAYS = 60
MAX_RULES = 64
MAX_EVENTS = 500
MAX_INT_DIGITS = 30
# Declared only: no timer enforces this in the stdlib toy.
TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}

DENY_CODES = (
    "missing_file", "oversized", "bad_json", "not_object", "unknown_key",
    "missing_field", "bad_type", "bad_value", "unknown_agent", "unknown_op",
    "bad_day", "events_out_of_order", "duplicate_rule_id", "unknown_rule_id",
    "not_owner", "bad_directive", "bad_on_zombie", "bad_on_unmeasured",
)
FINDING_CODES = (
    "book_over_cap", "budget_breach", "conflict", "cost_short",
    "creation_spike", "quota_breach", "unmeasured", "zombie_rule",
)
OPS = ("create", "renew", "retire", "apply")
CASE_KEYS = (
    "agents", "days", "as_of_day", "sunset_days", "quota_per_agent",
    "book_cap", "window_days", "max_creates_per_agent",
    "create_cost_actions", "renew_cost_actions", "actions_per_agent_day",
    "on_zombie", "on_unmeasured",
)
POSITIVE_KEYS = (
    "sunset_days", "quota_per_agent", "book_cap", "window_days",
    "max_creates_per_agent", "create_cost_actions", "renew_cost_actions",
    "actions_per_agent_day",
)
RULE_REQUIRED = ("id", "owner", "scope", "key", "directive", "created_day")
RULE_OPTIONAL = ("renewed_day", "retired_day")
EVENT_REQUIRED = ("day", "seq", "agent", "op", "rule_id")
EVENT_OPTIONAL = ("actions_spent",)
CREATE_REQUIRED = ("scope", "key", "directive")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


def esc(s):
    """Escape backslash and every non-printing character (one line out)."""
    esc_out = []
    for ch in s:
        if ch == "\\":
            esc_out.append("\\\\")
        elif ch.isprintable():
            esc_out.append(ch)
        elif ch == "\n":
            esc_out.append("\\n")
        elif ch == "\r":
            esc_out.append("\\r")
        elif ch == "\t":
            esc_out.append("\\t")
        else:
            o = ord(ch)
            if o < 0x100:
                esc_out.append("\\x%02x" % o)
            elif o < 0x10000:
                esc_out.append("\\u%04x" % o)
            else:
                esc_out.append("\\U%08x" % o)
    return "".join(esc_out)


# ---------------------------------------------------------------- loading
def _pairs_hook(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate object key")
        obj[k] = v
    return obj


def _no_constant(name):
    raise ValueError("non-finite constant")


def _finite_float(text):
    v = float(text)
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError("non-finite number")
    return v


def _short_int(text):
    if len(text.lstrip("-")) > MAX_INT_DIGITS:
        raise ValueError("integer too long")
    return int(text)


def load_json(path, role):
    try:
        with open(path, "rb") as fh:
            data = fh.read(CAP_BYTES + 1)
    except (OSError, ValueError):
        raise Deny("missing_file", "%s: cannot read %s" % (role, esc(path)))
    if len(data) > CAP_BYTES:
        raise Deny("oversized", "%s: more than %d bytes" % (role, CAP_BYTES))
    if data[:3] == b"\xef\xbb\xbf":
        raise Deny("bad_json", "%s: UTF-8 byte order mark" % role)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s: not UTF-8" % role)
    try:
        obj = json.loads(text, object_pairs_hook=_pairs_hook,
                         parse_constant=_no_constant,
                         parse_float=_finite_float, parse_int=_short_int)
    except (ValueError, RecursionError, OverflowError):
        raise Deny("bad_json", "%s: unparseable JSON" % role)
    if not isinstance(obj, dict):
        raise Deny("not_object", "%s: top level is not an object" % role)
    return obj


# ------------------------------------------------------------- validation
def _keys(obj, required, optional, where):
    extra = sorted(k for k in obj if k not in required and k not in optional)
    if extra:
        raise Deny("unknown_key", "%s: unknown key %s" % (where, esc(extra[0])))
    for k in required:
        if k not in obj:
            raise Deny("missing_field", "%s: missing %s" % (where, k))


def _int(v, where):
    if type(v) is not int:
        raise Deny("bad_type", "%s: expected an integer" % where)
    return v


def _str(v, where):
    if type(v) is not str:
        raise Deny("bad_type", "%s: expected a string" % where)
    if v == "":
        raise Deny("bad_value", "%s: empty string" % where)
    return v


def _directive(v, where):
    if type(v) is not str:
        raise Deny("bad_type", "%s: expected a string" % where)
    if v in ("require", "forbid"):
        return v
    if v.startswith("set:") and len(v) > 4:
        return v
    raise Deny("bad_directive", "%s: %s" % (where, esc(v)))


def validate_case(case):
    _keys(case, CASE_KEYS, (), "case")
    agents = case["agents"]
    if type(agents) is not list:
        raise Deny("bad_type", "case.agents: expected a list")
    for i, a in enumerate(agents):
        _str(a, "case.agents[%d]" % i)
    if len(set(agents)) != len(agents):
        raise Deny("bad_value", "case.agents: repeated agent")
    if not 1 <= len(agents) <= MAX_AGENTS:
        raise Deny("bad_value", "case.agents: count %d not in 1..%d"
                   % (len(agents), MAX_AGENTS))
    days = _int(case["days"], "case.days")
    if not 1 <= days <= MAX_DAYS:
        raise Deny("bad_value", "case.days: %d not in 1..%d" % (days, MAX_DAYS))
    for k in POSITIVE_KEYS:
        if _int(case[k], "case." + k) < 1:
            raise Deny("bad_value", "case.%s: must be >= 1" % k)
    if type(case["on_zombie"]) is not str or case["on_zombie"] not in ("HOLD", "ESCALATE"):
        raise Deny("bad_on_zombie", "case.on_zombie: must be HOLD or ESCALATE")
    if type(case["on_unmeasured"]) is not str or case["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured", "case.on_unmeasured: must be HOLD")
    as_of = _int(case["as_of_day"], "case.as_of_day")
    if not 0 <= as_of <= days:
        raise Deny("bad_day", "case.as_of_day: %d not in 0..%d" % (as_of, days))


def validate_rules(doc, case):
    _keys(doc, ("rules",), (), "rules")
    rules = doc["rules"]
    if type(rules) is not list:
        raise Deny("bad_type", "rules.rules: expected a list")
    if len(rules) > MAX_RULES:
        raise Deny("bad_value", "rules: %d rules over cap %d" % (len(rules), MAX_RULES))
    as_of = case["as_of_day"]
    seen = {}
    for i, r in enumerate(rules):
        where = "rules[%d]" % i
        if type(r) is not dict:
            raise Deny("bad_type", "%s: expected an object" % where)
        _keys(r, RULE_REQUIRED, RULE_OPTIONAL, where)
        rid = _str(r["id"], where + ".id")
        owner = _str(r["owner"], where + ".owner")
        _str(r["scope"], where + ".scope")
        _str(r["key"], where + ".key")
        _directive(r["directive"], where + ".directive")
        created = _int(r["created_day"], where + ".created_day")
        if not 0 <= created <= as_of:
            raise Deny("bad_day", "%s.created_day: %d not in 0..%d" % (where, created, as_of))
        for k in RULE_OPTIONAL:
            if k in r:
                v = _int(r[k], "%s.%s" % (where, k))
                if not created <= v <= as_of:
                    raise Deny("bad_day", "%s.%s: %d not in %d..%d" % (where, k, v, created, as_of))
        if owner not in case["agents"]:
            raise Deny("unknown_agent", "%s.owner: %s" % (where, esc(owner)))
        if rid in seen:
            raise Deny("duplicate_rule_id", "%s.id: %s" % (where, esc(rid)))
        seen[rid] = owner
    return seen


def validate_events(doc, case, owners):
    _keys(doc, ("events",), (), "events")
    events = doc["events"]
    if type(events) is not list:
        raise Deny("bad_type", "events.events: expected a list")
    if len(events) > MAX_EVENTS:
        raise Deny("bad_value", "events: %d events over cap %d" % (len(events), MAX_EVENTS))
    owners = dict(owners)
    prev = None
    for i, e in enumerate(events):
        where = "events[%d]" % i
        if type(e) is not dict:
            raise Deny("bad_type", "%s: expected an object" % where)
        for k in EVENT_REQUIRED:
            if k not in e:
                raise Deny("missing_field", "%s: missing %s" % (where, k))
        op = e["op"]
        if type(op) is not str:
            raise Deny("bad_type", "%s.op: expected a string" % where)
        if op not in OPS:
            raise Deny("unknown_op", "%s.op: %s" % (where, esc(op)))
        required = EVENT_REQUIRED + (CREATE_REQUIRED if op == "create" else ())
        _keys(e, required, EVENT_OPTIONAL, where)
        day = _int(e["day"], where + ".day")
        seq = _int(e["seq"], where + ".seq")
        agent = _str(e["agent"], where + ".agent")
        rid = _str(e["rule_id"], where + ".rule_id")
        if not 0 <= day <= case["days"]:
            raise Deny("bad_day", "%s.day: %d not in 0..%d" % (where, day, case["days"]))
        if day > case["as_of_day"]:
            raise Deny("bad_day", "%s.day: %d after as_of_day %d" % (where, day, case["as_of_day"]))
        if seq < 0:
            raise Deny("bad_value", "%s.seq: must be >= 0" % where)
        if "actions_spent" in e:
            if _int(e["actions_spent"], where + ".actions_spent") < 0:
                raise Deny("bad_value", "%s.actions_spent: must be >= 0" % where)
        if agent not in case["agents"]:
            raise Deny("unknown_agent", "%s.agent: %s" % (where, esc(agent)))
        if op == "create":
            _str(e["scope"], where + ".scope")
            _str(e["key"], where + ".key")
            _directive(e["directive"], where + ".directive")
        if prev is not None and (day, seq) <= prev:
            raise Deny("events_out_of_order", "%s: (day, seq) = (%d, %d) not after (%d, %d)"
                       % (where, day, seq, prev[0], prev[1]))
        prev = (day, seq)
        if op == "create":
            if rid in owners:
                raise Deny("duplicate_rule_id", "%s.rule_id: %s" % (where, esc(rid)))
            owners[rid] = agent
            if len(owners) > MAX_RULES:
                raise Deny("bad_value", "%s: rule total over cap %d" % (where, MAX_RULES))
        else:
            if rid not in owners:
                raise Deny("unknown_rule_id", "%s.rule_id: %s" % (where, esc(rid)))
            if op in ("renew", "retire") and owners[rid] != agent:
                raise Deny("not_owner", "%s: %s may not %s rule %s owned by %s"
                           % (where, esc(agent), op, esc(rid), esc(owners[rid])))


# ------------------------------------------------------------- semantics
def _clash(a, b):
    if a == "require" and b == "forbid" or a == "forbid" and b == "require":
        return True
    return a.startswith("set:") and b.startswith("set:") and a != b


def _pct(num, den):
    """num/den as a percent rounded half away from zero to 0.1."""
    if den < 0:
        num, den = -num, -den
    tenths = (2 * abs(num) * 1000 + den) // (2 * den)
    sign = "-" if num < 0 and tenths else ""
    return "%s%d.%d%%" % (sign, tenths // 10, tenths % 10)


def _frac(num, den):
    return str(Fraction(num, den))


def evaluate(case, rules, events):
    """Return (stdout_lines, exit_code) for validated input."""
    sunset = case["sunset_days"]
    counter = [0]
    book = {}
    for r in rules:
        book[r["id"]] = {
            "owner": r["owner"], "scope": r["scope"], "key": r["key"],
            "directive": r["directive"], "created": r["created_day"],
            "last": r.get("renewed_day", r["created_day"]),
            "retired": r.get("retired_day"),
        }

    def live(rule, d):
        counter[0] += 1
        if rule["created"] > d:
            return False
        if rule["retired"] is not None and rule["retired"] <= d:
            return False
        return d - rule["last"] <= sunset

    def state(rule, d):
        if rule is None:
            return "not_created"
        if rule["retired"] is not None and rule["retired"] <= d:
            return "retired"
        if rule["created"] > d:
            return "not_created"
        return "expired"

    day0_live = sum(1 for rid in list(book) if live(book[rid], 0))
    findings = []

    def add(e, code, severity, detail):
        findings.append((e["day"], e["seq"], code, detail, severity))

    spent_by = {}
    create_days = {}
    creates = 0
    retires = 0
    for e in sorted(events, key=lambda x: (x["day"], x["seq"])):
        d = e["day"]
        agent = e["agent"]
        op = e["op"]
        rid = e["rule_id"]
        spent = e.get("actions_spent")
        tag = "agent=%s op=%s rule=%s" % (esc(agent), op, esc(rid))
        if "actions_spent" not in e:
            add(e, "unmeasured", case["on_unmeasured"], tag)
        if op == "create":
            cost = case["create_cost_actions"]
            if spent is not None and spent < cost:
                add(e, "cost_short", "ESCALATE", "%s spent=%d cost=%d shortfall=%d"
                    % (tag, spent, cost, cost - spent))
            book[rid] = {"owner": agent, "scope": e["scope"], "key": e["key"],
                         "directive": e["directive"], "created": d, "last": d,
                         "retired": None}
            creates += 1
            create_days.setdefault(agent, []).append(d)
            lo = d - case["window_days"] + 1
            count = sum(1 for x in create_days[agent] if lo <= x <= d)
            limit = case["max_creates_per_agent"]
            if count > limit:
                add(e, "creation_spike", "ESCALATE", "agent=%s count=%d limit=%d diff=%d window=%d"
                    % (esc(agent), count, limit, count - limit, case["window_days"]))
        else:
            rule = book.get(rid)  # validated ids are always present; absent means not live
            ok = rule is not None and live(rule, d)
            if not ok:
                add(e, "zombie_rule", case["on_zombie"], "%s state=%s" % (tag, state(rule, d)))
            if op == "renew":
                cost = case["renew_cost_actions"]
                if spent is not None and spent < cost:
                    add(e, "cost_short", "ESCALATE", "%s spent=%d cost=%d shortfall=%d"
                        % (tag, spent, cost, cost - spent))
                if ok:
                    rule["last"] = d
            elif op == "retire":
                if ok:
                    rule["retired"] = d
                    retires += 1
        if spent is not None:
            bkey = (agent, d)
            spent_by[bkey] = spent_by.get(bkey, 0) + spent
            total = spent_by[bkey]
            limit = case["actions_per_agent_day"]
            if total > limit:
                add(e, "budget_breach", "ESCALATE", "agent=%s total=%d limit=%d excess=%d"
                    % (esc(agent), total, limit, total - limit))
        live_ids = sorted(x for x in list(book) if live(book[x], d))
        owned = {}
        for x in live_ids:
            owned[book[x]["owner"]] = owned.get(book[x]["owner"], 0) + 1
        quota = case["quota_per_agent"]
        for a in sorted(owned):
            if owned[a] > quota:
                add(e, "quota_breach", "ESCALATE", "agent=%s owned=%d quota=%d diff=%d"
                    % (esc(a), owned[a], quota, owned[a] - quota))
        cap = case["book_cap"]
        if len(live_ids) > cap:
            add(e, "book_over_cap", "ESCALATE", "live=%d cap=%d diff=%d"
                % (len(live_ids), cap, len(live_ids) - cap))
        for i in range(len(live_ids)):
            r1 = book[live_ids[i]]
            for j in range(i + 1, len(live_ids)):
                r2 = book[live_ids[j]]
                if r1["scope"] == r2["scope"] and r1["key"] == r2["key"] and _clash(r1["directive"], r2["directive"]):
                    add(e, "conflict", "ESCALATE", "r1=%s r2=%s scope=%s key=%s"
                        % (esc(live_ids[i]), esc(live_ids[j]), esc(r1["scope"]), esc(r1["key"])))

    as_of = case["as_of_day"]
    as_of_live = 0
    expiries = 0
    for x in list(book):
        rule = book[x]
        if live(rule, as_of):
            as_of_live += 1
        elif rule["created"] <= as_of and not (rule["retired"] is not None and rule["retired"] <= as_of):
            expiries += 1

    findings.sort(key=lambda f: (f[0], f[1], f[2], f[3]))
    lines = ["FINDING day=%d seq=%d severity=%s code=%s %s" % (f[0], f[1], f[4], f[2], f[3])
             for f in findings]
    delta = as_of_live - day0_live
    growth = _frac(delta, day0_live) if day0_live else "n/a"
    growth_pct = _pct(delta, day0_live) if day0_live else "n/a"
    ratio = _frac(retires, creates) if creates else "n/a"
    lines.append("METRICS day0_live=%d as_of_live=%d creates=%d retires=%d expiries=%d "
                 "net_growth=%s net_growth_pct=%s retire_create_ratio=%s rule_day_evals=%d"
                 % (day0_live, as_of_live, creates, retires, expiries, growth, growth_pct,
                    ratio, counter[0]))
    if not findings:
        lines.append("HEALTHY findings=0")
        return lines, 0
    verdict = "ESCALATE" if any(f[4] == "ESCALATE" for f in findings) else "HOLD"
    lines.append("%s %s findings=%d" % (verdict, findings[0][2], len(findings)))
    return lines, 1


def run_objects(case, rules_doc, events_doc):
    """Validate parsed objects and evaluate. Returns (exit, stdout, stderr)."""
    try:
        for name, obj in (("case", case), ("rules", rules_doc), ("events", events_doc)):
            if not isinstance(obj, dict):
                raise Deny("not_object", "%s: top level is not an object" % name)
        validate_case(case)
        owners = validate_rules(rules_doc, case)
        validate_events(events_doc, case, owners)
    except Deny as d:
        return 2, "", "DENY %s: %s\n" % (d.code, d.detail)
    lines, code = evaluate(case, rules_doc["rules"], events_doc["events"])
    return code, "".join(line + "\n" for line in lines), ""


def run_paths(paths):
    if len(paths) != 3:
        return 2, "", "DENY missing_file: usage: rulebook_gate.py <case.json> <rules.json> <events.json>\n"
    try:
        objs = [load_json(p, role) for p, role in zip(paths, ("case", "rules", "events"))]
    except Deny as d:
        return 2, "", "DENY %s: %s\n" % (d.code, d.detail)
    return run_objects(objs[0], objs[1], objs[2])


def main(argv):
    code, out, err = run_paths(argv[1:])
    if out:
        sys.stdout.buffer.write(out.encode("utf-8"))
        sys.stdout.flush()
    if err:
        sys.stderr.buffer.write(err.encode("utf-8"))
        sys.stderr.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
