#!/usr/bin/env python3
"""mutant_probe: run one gate file (original or mutated) against the probes.

Usage: python3 -B mutant_probe.py <gate.py>

Probes: every valid fixture in process against the oracle and expect.json,
every DENY fixture and the 65,536 B boundary fixture through the gate's CLI,
and the first 400 seeded streams against the oracle. Prints one line
"PROBE_DONE mismatches=<n>" when every probe ran, plus one "MISMATCH" line
per failed probe. An exception inside an in-process probe prints
"PROBE_EXCEPTION" and no PROBE_DONE line, so it is never a kill.
"""
import json
import os
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle  # noqa: E402
import streams  # noqa: E402

FX_DIR = os.path.join(HERE, "fixtures")
NAMES = ("case.json", "rules.json", "events.json")
CORPUS_N = 400


def load_gate(path):
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    mod = types.ModuleType("gate_under_probe")
    exec(compile(src, path, "exec"), mod.__dict__)
    return mod


def read(d):
    docs = []
    for n in NAMES:
        with open(os.path.join(d, n), encoding="utf-8") as fh:
            docs.append(json.load(fh))
    with open(os.path.join(d, "expect.json"), encoding="utf-8") as fh:
        return docs, json.load(fh)


def codes_of(text):
    return sorted({ln.split(" code=")[1].split(" ")[0] for ln in text.splitlines() if ln.startswith("FINDING ")})


def cli(gate_path, d):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-B", gate_path] + [os.path.join(d, n) for n in NAMES],
                       capture_output=True, timeout=30, env=env)
    return p.returncode, p.stdout, p.stderr


def main(argv):
    gate_path = os.path.abspath(argv[1])
    bad = []
    try:
        gate = load_gate(gate_path)
        valid = sorted(n for n in os.listdir(FX_DIR) if n != "deny")
        for name in valid:
            docs, want = read(os.path.join(FX_DIR, name))
            got = gate.run_objects(*docs)
            ref = oracle.judge(*docs)
            if (got[0], got[1]) != ref or got[0] != want["exit"] or codes_of(got[1]) != want["codes"]:
                bad.append("valid:" + name)
        rng_corpus = streams.corpus(CORPUS_N)
        for i, docs in enumerate(rng_corpus):
            got = gate.run_objects(*docs)
            if (got[0], got[1]) != oracle.judge(*docs):
                bad.append("stream:%d" % i)
                break
    except Exception as exc:  # a crash is not a kill
        print("PROBE_EXCEPTION %s" % type(exc).__name__)
        return 0
    deny_dir = os.path.join(FX_DIR, "deny")
    for name in sorted(os.listdir(deny_dir)):
        d = os.path.join(deny_dir, name)
        with open(os.path.join(d, "expect.json"), encoding="utf-8") as fh:
            want = json.load(fh)
        code, out, err = cli(gate_path, d)
        ok = (code == 2 and out == b"" and err.count(b"\n") == 1 and err.endswith(b"\n")
              and err.startswith(("DENY %s: " % want["deny"]).encode()))
        if not ok:
            bad.append("deny:" + name)
    d = os.path.join(FX_DIR, "boundary_caps")
    code, out, err = cli(gate_path, d)
    docs, want = read(d)
    if code != want["exit"] or err != b"" or out.decode("utf-8") != oracle.judge(*docs)[1]:
        bad.append("cli:boundary_caps")
    for b in bad:
        print("MISMATCH %s" % b)
    print("PROBE_DONE mismatches=%d" % len(bad))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
