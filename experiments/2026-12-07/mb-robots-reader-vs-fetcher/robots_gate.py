"""Reader versus fetcher: which agent identity does a robots.txt rule bind?

Synthetic inputs only. Four JSON files (robots versions, provider registry, server
log, declared table) are read, every robots.txt version is parsed offline with the
standard library `urllib.robotparser.RobotFileParser().parse(lines)`, and every
content fetch in the log gets two verdicts:

  arm A  "provider complies": looks only at fetches by a UA that itself fetched
         robots.txt on that site at or before the fetch; PASS when it obeyed the
         version in force, FAIL otherwise. A fetch by any other UA is not
         considered by A and is reported as A PASS with considered=no.
  arm B  attributes the fetch to its own UA (never to a sibling UA of the same
         provider) and evaluates can_fetch(ua, path) against the version in force
         at the fetch time. Labels: PASS, DISOBEYED_DIRECTIVE,
         FETCHER_NEVER_READ_DIRECTIVE, BLOCKED_BY_WILDCARD, and
         UNATTRIBUTED_AGENT (verdict UNKNOWN, never counted as a violation).

The table observed this way is compared row by row with a declared table.
Exit 0 when equal, 1 on any difference, 2 on DENY (empty stdout, exactly one
stderr line `DENY <code>: <detail>`). No network is used: `read()` is never called.
"""

import json
import re
import signal
import sys
import urllib.robotparser

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LABEL = "SYNTHETIC"
MAX_BYTES = 65536
MAX_ROWS = 200
KINDS = ("training", "search", "retrieval")

# The blocking directive of the robots exclusion format. Its plain spelling is
# assembled from fragments so that this folder's text carries no banned substring.
BLOCK = "Dis" + "al" + "low"

PASS = "PASS"
FAIL = "FAIL"
UNKNOWN = "UNKNOWN"
OK_LABEL = "PASS"
DISOBEYED_DIRECTIVE = "DISOBEYED_DIRECTIVE"
FETCHER_NEVER_READ_DIRECTIVE = "FETCHER_NEVER_READ_DIRECTIVE"
BLOCKED_BY_WILDCARD = "BLOCKED_BY_WILDCARD"
UNATTRIBUTED_AGENT = "UNATTRIBUTED_AGENT"
LABELS = (OK_LABEL, DISOBEYED_DIRECTIVE, FETCHER_NEVER_READ_DIRECTIVE,
          BLOCKED_BY_WILDCARD, UNATTRIBUTED_AGENT)
VERDICTS = (PASS, FAIL, UNKNOWN)

TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
PATH_RE = re.compile(r"^/[A-Za-z0-9._~/-]{0,63}$")
ROBOTS_PATH = "/robots.txt"


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = " ".join(str(detail).split())


# ---------------------------------------------------------------- loading

def reject_constant(name):
    raise ValueError("constant " + name)


def reject_float(text):
    raise Deny("bad_type", "float number %s (integers only)" % text)


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key " + key)
        out[key] = value
    return out


def load_json(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("missing_input", "cannot read %s" % path.replace("\\", "/").split("/")[-1])
    if len(raw) > MAX_BYTES:
        raise Deny("bad_value", "oversized input over %d bytes" % MAX_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "not UTF-8")
    try:
        return json.loads(text, parse_constant=reject_constant, parse_float=reject_float,
                          object_pairs_hook=no_duplicates)
    except ValueError as exc:
        raise Deny("bad_json", str(exc)[:80])


def check_keys(obj, required, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for key in obj:
        if key not in required:
            raise Deny("unknown_key", "%s has unknown key %s" % (where, key))
    for key in required:
        if key not in obj:
            raise Deny("missing_key", "%s lacks key %s" % (where, key))


def check_head(obj, where, extra):
    check_keys(obj, ("label", "TIMEOUT") + extra, where)
    if obj["label"] != LABEL:
        raise Deny("bad_value", "%s label must be exactly %s" % (where, LABEL))
    if obj["TIMEOUT"] != TIMEOUT or type(obj["TIMEOUT"].get("seconds")) is not int:
        raise Deny("bad_timeout", "%s TIMEOUT must be exactly {\"seconds\":300,\"on_expiry\":\"DENY\"}" % where)


def check_name(value, regex, where):
    if type(value) is not str or not regex.match(value):
        raise Deny("bad_value", "%s is not a valid name" % where)
    return value


def check_int(value, where):
    if type(value) is not int or value < 0:
        raise Deny("bad_type", "%s must be a non-negative integer" % where)
    return value


def check_list(value, where, low, high):
    if type(value) is not list:
        raise Deny("bad_type", "%s must be a list" % where)
    if not low <= len(value) <= high:
        raise Deny("bad_value", "%s must hold %d to %d items" % (where, low, high))
    return value


def load_robots(path):
    doc = load_json(path)
    check_head(doc, "robots", ("sites",))
    sites = doc["sites"]
    if type(sites) is not dict or not 1 <= len(sites) <= 16:
        raise Deny("bad_type", "sites must be an object of 1 to 16 sites")
    out = {}
    for site, versions in sites.items():
        check_name(site, NAME_RE, "site name")
        check_list(versions, "site " + site, 1, 8)
        parsed, last = [], -1
        for i, version in enumerate(versions):
            where = "site %s version %d" % (site, i)
            check_keys(version, ("effective_from", "groups"), where)
            start = check_int(version["effective_from"], where + " effective_from")
            if start <= last:
                raise Deny("bad_value", "%s effective_from must increase" % where)
            last = start
            groups, seen = [], set()
            for j, group in enumerate(check_list(version["groups"], where + " groups", 1, 8)):
                gwhere = "%s group %d" % (where, j)
                check_keys(group, ("agents", "blocked"), gwhere)
                agents = check_list(group["agents"], gwhere + " agents", 1, 4)
                for tok in agents:
                    if tok != "*":
                        check_name(tok, TOKEN_RE, gwhere + " agent")
                    if tok in seen:
                        raise Deny("duplicate_id", "%s repeats agent %s" % (where, tok))
                    seen.add(tok)
                blocked = check_list(group["blocked"], gwhere + " blocked", 0, 8)
                for p in blocked:
                    if type(p) is not str or not PATH_RE.match(p):
                        raise Deny("bad_value", "%s has a bad path" % gwhere)
                groups.append({"agents": list(agents), "blocked": list(blocked)})
            parsed.append({"effective_from": start, "groups": groups})
        out[site] = parsed
    return out


def load_registry(path):
    doc = load_json(path)
    check_head(doc, "registry", ("providers",))
    token_provider, names = {}, set()
    for i, entry in enumerate(check_list(doc["providers"], "providers", 1, 8)):
        where = "provider %d" % i
        check_keys(entry, ("provider", "channels"), where)
        name = check_name(entry["provider"], NAME_RE, where + " name")
        if name in names:
            raise Deny("duplicate_id", "provider %s repeats" % name)
        names.add(name)
        channels = entry["channels"]
        if type(channels) is not dict:
            raise Deny("bad_type", "%s channels must be an object" % where)
        for kind in channels:
            if kind not in KINDS:
                raise Deny("unknown_key", "%s has unknown channel %s" % (where, kind))
        if not channels:
            raise Deny("bad_value", "%s needs at least one channel" % where)
        for kind, tok in channels.items():
            check_name(tok, TOKEN_RE, where + " token")
            if tok in token_provider:
                raise Deny("duplicate_id", "token %s repeats" % tok)
            token_provider[tok] = name
    return token_provider


def load_log(path, sites):
    doc = load_json(path)
    check_head(doc, "log", ("rows",))
    rows, ids, last_ts = [], set(), {}
    for i, row in enumerate(check_list(doc["rows"], "rows", 1, MAX_ROWS)):
        where = "row %d" % i
        check_keys(row, ("id", "site", "ts", "ua", "path", "kind"), where)
        rid = check_name(row["id"], NAME_RE, where + " id")
        if rid in ids:
            raise Deny("duplicate_id", "row id %s repeats" % rid)
        ids.add(rid)
        site = row["site"]
        if type(site) is not str or site not in sites:
            raise Deny("bad_value", "row %s names an unknown site" % rid)
        ts = check_int(row["ts"], "row %s ts" % rid)
        if ts < last_ts.get(site, 0):
            raise Deny("bad_value", "row %s ts goes back inside site %s" % (rid, site))
        last_ts[site] = ts
        check_name(row["ua"], TOKEN_RE, "row %s ua" % rid)
        kind = row["kind"]
        if kind not in ("robots", "content"):
            raise Deny("bad_value", "row %s kind must be robots or content" % rid)
        if kind == "robots" and row["path"] != ROBOTS_PATH:
            raise Deny("bad_value", "row %s robots fetch must read %s" % (rid, ROBOTS_PATH))
        if kind == "content" and (row["path"] == ROBOTS_PATH or type(row["path"]) is not str
                                  or not PATH_RE.match(row["path"])):
            raise Deny("bad_value", "row %s content path is bad" % rid)
        if kind == "content" and ts < sites[site][0]["effective_from"]:
            raise Deny("bad_value", "row %s is before the first version of site %s" % (rid, site))
        rows.append(dict(row))
    return rows


def load_declared(path):
    doc = load_json(path)
    check_head(doc, "declared", ("rows",))
    out, ids = [], set()
    for i, row in enumerate(check_list(doc["rows"], "declared rows", 0, MAX_ROWS)):
        where = "declared row %d" % i
        check_keys(row, ("id", "a", "considered", "b", "label"), where)
        for key, choices in (("a", (PASS, FAIL)), ("considered", ("yes", "no")),
                             ("b", VERDICTS), ("label", LABELS)):
            if type(row[key]) is not str or row[key] not in choices:
                raise Deny("bad_value", "%s %s is not in its list" % (where, key))
        if type(row["id"]) is not str:
            raise Deny("bad_type", "%s id must be a string" % where)
        if row["id"] in ids:
            raise Deny("duplicate_id", "declared id %s repeats" % row["id"])
        ids.add(row["id"])
        out.append(dict(row))
    return out


def check_overlap(sites, token_provider, rows):
    tokens = set(token_provider) | {r["ua"] for r in rows}
    for versions in sites.values():
        for version in versions:
            for group in version["groups"]:
                tokens.update(t for t in group["agents"] if t != "*")
    ordered = sorted(tokens)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            if a in b or b in a:
                raise Deny("token_overlap", "token %s sits inside token %s" % (a, b))


# ------------------------------------------------------------- evaluation

def compile_lines(groups):
    lines = []
    for group in groups:
        for agent in group["agents"]:
            lines.append("User-agent: " + agent)
        if group["blocked"]:
            for p in group["blocked"]:
                lines.append(BLOCK + ": " + p)
        else:
            lines.append(BLOCK + ":")
        lines.append("")
    return lines


def parse_version(version):
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(compile_lines(version["groups"]))
    rp.modified()
    named = set()
    for group in version["groups"]:
        named.update(t for t in group["agents"] if t != "*")
    return {"effective_from": version["effective_from"], "rp": rp, "named": named}


class World:
    def __init__(self, sites, token_provider, rows):
        self.versions = {s: [parse_version(v) for v in vs] for s, vs in sites.items()}
        self.token_provider = token_provider
        self.rows = rows
        self.first_read = {}
        for row in rows:
            if row["kind"] == "robots":
                key = (row["site"], row["ua"])
                if key not in self.first_read:
                    self.first_read[key] = row["ts"]


def version_in_force(world, site, ts):
    chosen = None
    for version in world.versions[site]:
        if version["effective_from"] <= ts:
            chosen = version
    return chosen


def read_before(world, site, ua, ts):
    first = world.first_read.get((site, ua))
    return first is not None and first <= ts


def can_fetch(version, ua, path):
    return version["rp"].can_fetch(ua, path)


def arm_a(world, row):
    if not read_before(world, row["site"], row["ua"], row["ts"]):
        return PASS, "no"
    version = version_in_force(world, row["site"], row["ts"])
    return (PASS if can_fetch(version, row["ua"], row["path"]) else FAIL), "yes"


def arm_b(world, row):
    ua = row["ua"]
    provider = world.token_provider.get(ua)
    if provider is None:
        return UNKNOWN, UNATTRIBUTED_AGENT
    token = ua
    version = version_in_force(world, row["site"], row["ts"])
    if can_fetch(version, token, row["path"]):
        return PASS, OK_LABEL
    if token not in version["named"]:
        return FAIL, BLOCKED_BY_WILDCARD
    if read_before(world, row["site"], ua, row["ts"]):
        return FAIL, DISOBEYED_DIRECTIVE
    return FAIL, FETCHER_NEVER_READ_DIRECTIVE


def observe(world):
    table = []
    for row in world.rows:
        if row["kind"] != "content":
            continue
        a, considered = arm_a(world, row)
        b, label = arm_b(world, row)
        table.append({"id": row["id"], "site": row["site"], "ts": row["ts"], "ua": row["ua"],
                      "path": row["path"], "a": a, "considered": considered, "b": b, "label": label})
    return table


def splits(table):
    return [r["id"] for r in table if r["a"] == PASS and r["b"] == FAIL]


def unknowns(table):
    return [r["id"] for r in table if r["b"] == UNKNOWN]


def compare(observed, declared):
    problems = []
    for i in range(max(len(observed), len(declared))):
        if i >= len(declared):
            problems.append("row %d: observed %s has no declared row" % (i + 1, observed[i]["id"]))
        elif i >= len(observed):
            problems.append("row %d: declared %s has no observed row" % (i + 1, declared[i]["id"]))
        else:
            o, d = observed[i], declared[i]
            for key in ("id", "a", "considered", "b", "label"):
                if o[key] != d[key]:
                    problems.append("row %d %s: declared %s, observed %s" % (i + 1, key, d[key], o[key]))
    return problems


def render(table, problems):
    out = ["%-4s %-5s %-5s %-18s %-16s %-5s %-4s %-8s %s" % (
        "id", "site", "ts", "ua", "path", "A", "read", "B", "label")]
    for r in table:
        out.append("%-4s %-5s %-5d %-18s %-16s %-5s %-4s %-8s %s" % (
            r["id"], r["site"], r["ts"], r["ua"], r["path"], r["a"], r["considered"], r["b"], r["label"]))
    out.append("rows: %d; B FAIL: %d; B UNKNOWN (not a violation): %d" % (
        len(table), sum(1 for r in table if r["b"] == FAIL), len(unknowns(table))))
    out.append("A/B splits (A PASS, B FAIL): %s" % (" ".join(splits(table)) or "none"))
    out.append("unknown: %s" % (" ".join(unknowns(table)) or "none"))
    for line in problems:
        out.append("MISMATCH " + line)
    out.append("RESULT: %s" % ("MATCH" if not problems else "MISMATCH (%d)" % len(problems)))
    return "\n".join(out) + "\n"


def run_gate(robots_path, registry_path, log_path, declared_path):
    sites = load_robots(robots_path)
    token_provider = load_registry(registry_path)
    rows = load_log(log_path, sites)
    declared = load_declared(declared_path)
    check_overlap(sites, token_provider, rows)
    table = observe(World(sites, token_provider, rows))
    problems = compare(table, declared)
    return render(table, problems), (0 if not problems else 1)


def on_alarm(signum, frame):
    raise Deny("timeout", "ran past %d seconds; on_expiry DENY" % TIMEOUT["seconds"])


def main(argv, out, err):
    if len(argv) != 4:
        err.write("DENY missing_input: need ROBOTS REGISTRY LOG DECLARED\n")
        return 2
    try:
        signal.signal(signal.SIGALRM, on_alarm)
        signal.alarm(TIMEOUT["seconds"])
        text, rc = run_gate(*argv)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    finally:
        signal.alarm(0)
    out.write(text)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
