"""W60 v5 reference checker for the FIX-R2-3 / FIX-R3-3 / FIX-R3-7 receipt and seed rules (stdlib). Build specification demo.
Usage: python3 -I -B receipt_check_v5.py --out DIR CASE.json
CASE.json = {"stamp_a_sha256": <hex>, "receipts": [<file name>, ...], "receipt_dir": <folder holding them>,
             "stamp_b": {"stamp_a_sha256": <hex>, "seed": <int>} or null, "used_seeds": [...], "prereg_id": <str>,
             "ork_log": [{"prereg_id": <str>, "stamp_a_sha256": <hex>, "receipt": <file name>}, ...],
             "experiment": {"readme_preregs": [{"prereg_id": <str>, "status": "active"|"abandoned", "reason": <str>}, ...],
                            "ork_experiment_preregs": [<prereg_id>, ...], "stamp_a_prereg_id": <str>}}
v5 optional Stamp B field: "prereg_id".
v5 changes:
  * FIX-R4-2: the seed comes only from the lowest-numbered receipt (smallest NNN in ORK-RECEIPT-NNN.txt, Ork's record order),
    never from the order of the Smith list; Stamp B seed must equal it;
  * FIX-R4-3: the prereg id is checked across the whole experiment: the README list of every prereg_id of the experiment
    (abandoned ones included, each with a reason) must equal Ork's experiment-level record; this prereg must be in it; Stamp A
    and Stamp B (if it names a prereg) must name this prereg; every prereg in Ork's log that has a receipt for this Stamp A hash
    must be in both lists. Checked first. DENY prereg_mismatch.
Rules (DONE-WHEN B21, B23, B24):
  * receipt grammar checked with fullmatch (no trailing blank line); received-utc must be a real UTC date-time;
  * the receipts listed for this prereg must be exactly the receipts in Ork's log for this prereg (same count, same names);
  * every listed receipt must be valid and name the same prereg in Ork's log;
  * more than one distinct Stamp A hash among the prereg's receipts = resubmission: DENY stamp_a_resubmitted, no seed;
  * seed = int.from_bytes(SHA-256(stamp_a_sha256_ascii + token_bytes)[:8], "big") % 10**9, from the lowest-numbered receipt;
  * if that seed is in used seeds: DENY seed_collision, the receipt and the colliding seed are kept; no new token;
  * Stamp B, if given, must carry the Stamp A hash and the derived seed.
Writes DIR/receipt_check_v5.out. Exit 0 ACCEPT, 2 DENY."""
import datetime, hashlib, json, os, re, sys
sys.dont_write_bytecode = True
def usage(msg):
    sys.stderr.write(f"usage: receipt_check_v5.py --out DIR CASE.json ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out"); rest = args[:i] + args[i + 2:]
if i + 1 >= len(args) or len(rest) != 1: usage("--out needs one value and exactly one CASE.json")
OUTD = os.path.realpath(args[i + 1])
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
GRAMMAR = re.compile(rb"ork-receipt/1\nstamp-a-sha256:([0-9a-f]{64})\ntoken:([A-Za-z0-9_-]{32,128})\nreceived-utc:([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)\nork-ack:[A-Za-z0-9_-]{1,64}\n")
def check_receipt(data):
    m = GRAMMAR.fullmatch(data)
    if not m: return None, "grammar"
    try: datetime.datetime.strptime(m.group(3).decode(), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError: return None, "received-utc is not a real date-time"
    return (m.group(1).decode(), m.group(2)), "ok"
RNAME = re.compile(r"ORK-RECEIPT-([0-9]{3})\.txt", re.ASCII)
def derive(stamp_a, token):
    return int.from_bytes(hashlib.sha256(stamp_a.encode("ascii") + token).digest()[:8], "big") % 10 ** 9
def main():
    case = json.load(open(rest[0]))
    base = os.path.dirname(os.path.realpath(rest[0]))
    rdir = os.path.join(base, case["receipt_dir"])
    lines = []; verdict = "ACCEPT"; why = ""
    pid = case["prereg_id"]
    ex = case.get("experiment")
    if not isinstance(ex, dict) or not all(k in ex for k in ("readme_preregs", "ork_experiment_preregs", "stamp_a_prereg_id")):
        verdict, why = "DENY", "prereg_mismatch experiment record missing"
    else:
        rl = ex["readme_preregs"]; rd = [e["prereg_id"] for e in rl]; oe = list(ex["ork_experiment_preregs"])
        linked = sorted(set(e["prereg_id"] for e in case["ork_log"] if e["stamp_a_sha256"] == case["stamp_a_sha256"]))
        sb0 = case.get("stamp_b") or {}
        lines.append(f"experiment prereg ids: README {sorted(rd)}, Ork experiment record {sorted(oe)}; Ork log preregs with this Stamp A: {linked}")
        bad = []
        if sorted(rd) != sorted(oe) or len(set(rd)) != len(rd): bad.append("README list differs from Ork experiment record")
        if any(e.get("status") == "abandoned" and not str(e.get("reason", "")).strip() for e in rl): bad.append("abandoned prereg without reason")
        if any(e.get("status") not in ("active", "abandoned") for e in rl): bad.append("unknown status")
        if pid not in rd or pid not in oe: bad.append(f"{pid} not in the experiment lists")
        if ex["stamp_a_prereg_id"] != pid: bad.append(f"Stamp A names {ex['stamp_a_prereg_id']}, case is {pid}")
        if "prereg_id" in sb0 and sb0["prereg_id"] != pid: bad.append(f"Stamp B names {sb0['prereg_id']}, case is {pid}")
        miss = [p for p in linked if p not in rd or p not in oe]
        if miss: bad.append(f"prereg with a receipt for this Stamp A missing from the experiment lists: {miss}")
        if bad: verdict, why = "DENY", "prereg_mismatch " + "; ".join(bad)
    logged = [e["receipt"] for e in case["ork_log"] if e["prereg_id"] == pid]
    listed = list(case["receipts"])
    lines.append(f"prereg {pid}: receipts listed {len(listed)}, receipts in Ork log {len(logged)}")
    if verdict == "ACCEPT" and sorted(listed) != sorted(logged): verdict, why = "DENY", "receipt_inventory_mismatch"
    parsed = []
    if verdict == "ACCEPT":
        for name in listed:
            if not RNAME.fullmatch(name): verdict, why = "DENY", f"receipt_invalid {name}"; break
    if verdict == "ACCEPT":
        for name in listed:
            p = os.path.join(rdir, name)
            if not os.path.isfile(p): verdict, why = "DENY", f"receipt_missing {name}"; break
            r, st = check_receipt(open(p, "rb").read())
            lines.append(f"   {name}: {st}")
            if r is None: verdict, why = "DENY", f"receipt_invalid {name}"; break
            parsed.append((name, r[0], r[1]))
    if verdict == "ACCEPT":
        hashes = sorted(set(h for _, h, _ in parsed))
        lines.append(f"distinct Stamp A hashes among receipts: {len(hashes)}")
        if len(hashes) != 1 or hashes[0] != case["stamp_a_sha256"]: verdict, why = "DENY", "stamp_a_resubmitted"
    seed = None
    if verdict == "ACCEPT":
        first = min(parsed, key=lambda t: int(RNAME.fullmatch(t[0]).group(1)))
        seed = derive(first[1], first[2])
        lines.append(f"seed derived from the lowest-numbered receipt {first[0]}: {seed}")
        if seed in set(case["used_seeds"]): verdict, why = "DENY", f"seed_collision {seed} (receipt kept)"
    if verdict == "ACCEPT" and case.get("stamp_b") is not None:
        sb = case["stamp_b"]
        if sb["stamp_a_sha256"] != case["stamp_a_sha256"] or sb["seed"] != seed: verdict, why = "DENY", "stamp_b_mismatch"
        else: lines.append("Stamp B matches the Stamp A hash and the derived seed")
    lines.append(f"{verdict}{': ' + why if why else ''}")
    os.makedirs(OUTD, exist_ok=True)
    open(os.path.join(OUTD, "receipt_check_v5.out"), "w").write("\n".join(lines) + "\n")
    if verdict == "ACCEPT": sys.stdout.write("\n".join(lines) + "\n"); return 0
    sys.stderr.write(f"{verdict}: {why}\n"); return 2
sys.exit(main())
