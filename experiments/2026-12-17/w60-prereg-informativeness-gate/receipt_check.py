"""W60 build receipt, seed and prereg-id rules (stdlib). Based on the v5 reference rules, with X12/X15/X18/X19.
Usage: python3 -I -B receipt_check.py --out DIR --ork-record ORK_RECORD.json CASE.json
--ork-record is Ork's own experiment record, read from Ork's side (X19), never a copy inside CASE.json:
  {"experiment_preregs": [<prereg_id>, ...],
   "log": [{"prereg_id": <str>, "stamp_a_sha256": <hex>, "receipt": <file name>}, ...]}
CASE.json = {"prereg_id": <str>, "stamp_a_sha256": <hex>, "receipt_dir": <folder>, "receipts": [<file name>, ...],
             "stamp_b": {"stamp_a_sha256": <hex>, "seed": <int>, "prereg_id": <str optional>} or null,
             "used_seeds": [...], "readme_preregs": [{"prereg_id": <str>, "status": "active"|"abandoned", "reason": <str>}],
             "stamp_a_prereg_id": <str>}
A CASE.json that carries an "experiment" block or "ork_log" (a copy of Ork's record) is refused: DENY ork_record_in_case.
Rules:
  * receipt names are basenames only and fullmatch ORK-RECEIPT-NNN.txt with NNN 001..999; 000, other widths, "..",
    a path separator and the unnumbered ORK-RECEIPT.txt -> DENY receipt_invalid (X15, X18);
  * a receipt must be a regular file opened with O_NOFOLLOW; a symbolic link -> DENY receipt_invalid (X18);
  * grammar by fullmatch; received-utc a real UTC date-time;
  * prereg ids across the experiment: README list == Ork experiment record, abandoned ones need a reason, this prereg in
    both lists, Stamp A (and Stamp B if it names a prereg) names this prereg, every prereg in Ork's log with a receipt for
    this Stamp A hash is in both lists; else DENY prereg_mismatch;
  * listed receipts == receipts in Ork's log for this prereg; else DENY receipt_inventory_mismatch;
  * more than one distinct Stamp A hash among the prereg's receipts -> DENY stamp_a_resubmitted;
  * one token used by two receipts of the same prereg -> DENY token_reused (X15);
  * seed = int.from_bytes(SHA-256(stamp_a_sha256_ascii + token_bytes)[:8], "big") % 10**9, from the lowest-numbered receipt only;
  * seed in used seeds -> DENY seed_collision (receipt kept);
  * Stamp B, if given, must carry the Stamp A hash and that seed; else DENY stamp_b_mismatch.
Exit 0 ACCEPT, 2 DENY. Writes DIR/receipt_check.out."""
import datetime, errno, hashlib, json, os, re, stat, sys
sys.dont_write_bytecode = True
def usage(msg):
    sys.stderr.write(f"usage: receipt_check.py --out DIR --ork-record ORK_RECORD.json CASE.json ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
def take(flag):
    if args.count(flag) != 1: usage(f"{flag} is required exactly once")
    i = args.index(flag)
    if i + 1 >= len(args): usage(f"{flag} needs one value")
    v = args[i + 1]; del args[i:i + 2]; return v
OUTD = os.path.realpath(take("--out")); ORK = take("--ork-record")
if len(args) != 1: usage("exactly one CASE.json is required")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
def read_regular(path):
    try: fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError as e:
        if e.errno == errno.ELOOP: return None, "symlink"
        return None, "missing"
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): return None, "not a regular file"
        buf = b""
        while len(buf) <= 65536:
            b = os.read(fd, 65537 - len(buf))
            if not b: break
            buf += b
        return buf, "ok"
    finally: os.close(fd)
GRAMMAR = re.compile(rb"ork-receipt/1\nstamp-a-sha256:([0-9a-f]{64})\ntoken:([A-Za-z0-9_-]{32,128})\nreceived-utc:([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)\nork-ack:[A-Za-z0-9_-]{1,64}\n")
def check_receipt(data):
    m = GRAMMAR.fullmatch(data)
    if not m: return None, "grammar"
    try: datetime.datetime.strptime(m.group(3).decode(), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError: return None, "received-utc is not a real date-time"
    return (m.group(1).decode(), m.group(2)), "ok"
RNAME = re.compile(r"ORK-RECEIPT-([0-9]{3})\.txt", re.ASCII)
def name_ok(name):
    if type(name) is not str or "/" in name or ".." in name or os.path.basename(name) != name: return False
    m = RNAME.fullmatch(name)
    return bool(m) and m.group(1) != "000"
def derive(stamp_a, token):
    return int.from_bytes(hashlib.sha256(stamp_a.encode("ascii") + token).digest()[:8], "big") % 10 ** 9
def deny(lines, why):
    lines.append(f"DENY: {why}")
    os.makedirs(OUTD, exist_ok=True)
    open(os.path.join(OUTD, "receipt_check.out"), "w").write("\n".join(lines) + "\n")
    sys.stderr.write(f"DENY: {why}\n"); return 2
def main():
    lines = []
    try:
        case = json.load(open(args[0], encoding="utf-8"))
        ork = json.load(open(ORK, encoding="utf-8"))
    except (OSError, ValueError): return deny(lines, "receipt_invalid case or Ork record unreadable")
    if "experiment" in case or "ork_log" in case: return deny(lines, "ork_record_in_case")
    if not isinstance(ork, dict) or "experiment_preregs" not in ork or "log" not in ork:
        return deny(lines, "prereg_mismatch Ork experiment record missing")
    need = ("prereg_id", "stamp_a_sha256", "receipt_dir", "receipts", "used_seeds", "readme_preregs", "stamp_a_prereg_id")
    if not isinstance(case, dict) or any(k not in case for k in need): return deny(lines, "prereg_mismatch case incomplete")
    pid = case["prereg_id"]; sa = case["stamp_a_sha256"]; log = ork["log"]
    rl = case["readme_preregs"]; rd = [e["prereg_id"] for e in rl]; oe = list(ork["experiment_preregs"])
    linked = sorted(set(e["prereg_id"] for e in log if e["stamp_a_sha256"] == sa))
    sb0 = case.get("stamp_b") or {}
    lines.append(f"experiment prereg ids: README {sorted(rd)}, Ork experiment record {sorted(oe)}; Ork log preregs with this Stamp A: {linked}")
    bad = []
    if sorted(rd) != sorted(oe) or len(set(rd)) != len(rd): bad.append("README list differs from Ork experiment record")
    if any(e.get("status") == "abandoned" and not str(e.get("reason", "")).strip() for e in rl): bad.append("abandoned prereg without reason")
    if any(e.get("status") not in ("active", "abandoned") for e in rl): bad.append("unknown status")
    if pid not in rd or pid not in oe: bad.append(f"{pid} not in the experiment lists")
    if case["stamp_a_prereg_id"] != pid: bad.append(f"Stamp A names {case['stamp_a_prereg_id']}, case is {pid}")
    if "prereg_id" in sb0 and sb0["prereg_id"] != pid: bad.append(f"Stamp B names {sb0['prereg_id']}, case is {pid}")
    miss = [p for p in linked if p not in rd or p not in oe]
    if miss: bad.append(f"prereg with a receipt for this Stamp A missing from the experiment lists: {miss}")
    if bad: return deny(lines, "prereg_mismatch " + "; ".join(bad))
    logged = [e["receipt"] for e in log if e["prereg_id"] == pid]
    listed = list(case["receipts"])
    lines.append(f"prereg {pid}: receipts listed {len(listed)}, receipts in Ork log {len(logged)}")
    for name in listed + logged:
        if not name_ok(name): return deny(lines, f"receipt_invalid {name}")
    if sorted(map(str, listed)) != sorted(map(str, logged)): return deny(lines, "receipt_inventory_mismatch")
    base = os.path.dirname(os.path.realpath(args[0]))
    rdir = os.path.join(base, case["receipt_dir"])
    parsed = []
    for name in listed:
        data, st = read_regular(os.path.join(rdir, name))
        if data is None:
            if st == "missing": return deny(lines, f"receipt_missing {name}")
            lines.append(f"   {name}: {st}"); return deny(lines, f"receipt_invalid {name}")
        r, st = check_receipt(data)
        lines.append(f"   {name}: {st}")
        if r is None: return deny(lines, f"receipt_invalid {name}")
        parsed.append((name, r[0], r[1]))
    hashes = sorted(set(h for _, h, _ in parsed))
    lines.append(f"distinct Stamp A hashes among receipts: {len(hashes)}")
    if not parsed: return deny(lines, "receipt_invalid no receipt")
    if len(hashes) != 1 or hashes[0] != sa: return deny(lines, "stamp_a_resubmitted")
    toks = [t for _, _, t in parsed]
    if len(set(toks)) != len(toks): return deny(lines, "token_reused")
    first = min(parsed, key=lambda t: int(RNAME.fullmatch(t[0]).group(1)))
    seed = derive(first[1], first[2])
    lines.append(f"seed derived from the lowest-numbered receipt {first[0]}: {seed}")
    if seed in set(case["used_seeds"]): return deny(lines, f"seed_collision {seed} (receipt kept)")
    if case.get("stamp_b") is not None:
        sb = case["stamp_b"]
        if sb["stamp_a_sha256"] != sa or sb["seed"] != seed: return deny(lines, "stamp_b_mismatch")
        lines.append("Stamp B matches the Stamp A hash and the derived seed")
    lines.append("ACCEPT")
    os.makedirs(OUTD, exist_ok=True)
    open(os.path.join(OUTD, "receipt_check.out"), "w").write("\n".join(lines) + "\n")
    sys.stdout.write("\n".join(lines) + "\n"); return 0
sys.exit(main())
