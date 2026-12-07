"""Demo on the synthetic plants. Writes nothing; stdout is equal to transcript.md."""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import robots_gate as G  # noqa: E402

FX = os.path.join(HERE, "fixtures")
NAMES = ("robots.json", "registry.json", "log.json", "declared.json")


def args(*parts):
    return [os.path.join(FX, *parts, n) for n in NAMES]


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    rc = G.main(argv, out, err)
    return rc, out.getvalue(), err.getvalue()


def main():
    plants = args("valid", "plants")
    sites = G.load_robots(plants[0])
    token_provider = G.load_registry(plants[1])
    rows = G.load_log(plants[2], sites)
    world = G.World(sites, token_provider, rows)
    table = G.observe(world)
    by_id = {r["id"]: r for r in table}

    print("# Reader versus fetcher: demo (SYNTHETIC inputs, no network)")
    print()
    print("## 1. Inputs")
    print("sites: %d; robots versions: %d; registered tokens: %d; log rows: %d (content %d)" % (
        len(sites), sum(len(v) for v in sites.values()), len(token_provider), len(rows),
        sum(1 for r in rows if r["kind"] == "content")))
    print("providers: %s" % ", ".join(sorted(set(token_provider.values()))))
    print()
    print("## 2. Observed table (arm A and arm B on every content fetch)")
    rc, out, err = run(plants)
    sys.stdout.write(out)
    print("exit=%d stderr_bytes=%d" % (rc, len(err)))
    print()
    print("## 3. The only A/B splits")
    for rid in G.splits(table):
        r = by_id[rid]
        print("%s: %s fetched %s at ts %d; A saw read=%s and says %s; B says %s %s" % (
            rid, r["ua"], r["path"], r["ts"], r["considered"], r["a"], r["b"], r["label"]))
    print("unknown (never a violation): %s" % " ".join(G.unknowns(table)))
    print()
    print("## 4. Version in force at the boundary (site p5, effective_from 500)")
    for rid in ("c9", "c10"):
        r = by_id[rid]
        print("%s: ts %d -> A %s, B %s %s" % (rid, r["ts"], r["a"], r["b"], r["label"]))
    print()
    print("## 5. Wrong declared table gives exit 1")
    rc, out, err = run(args("valid", "plants")[:3] + [os.path.join(FX, "mismatch", "b_reads_like_a", "declared.json")])
    print("exit=%d" % rc)
    print([line for line in out.splitlines() if line.startswith(("MISMATCH", "RESULT"))])
    print()
    print("## 6. Bad input gives exit 2, empty stdout, one stderr line")
    rc, out, err = run(args("deny", "unknown_key__log_row"))
    print("exit=%d stdout_bytes=%d" % (rc, len(out)))
    sys.stdout.write(err)
    rc, out, err = run(args("deny", "missing_input__log"))
    print("exit=%d stdout_bytes=%d" % (rc, len(out)))
    sys.stdout.write(err)


if __name__ == "__main__":
    main()
