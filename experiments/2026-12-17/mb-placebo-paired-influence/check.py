"""Pinned check for the placebo-paired influence toy (stdlib only). Pinned by sha256 in PREREG.md.

Steps:
 1. verify that generate.py, score.py and SEEDS.json match the sha256 values written in PREREG.md;
 2. regenerate the observations and the hidden table from the preregistered seeds into a fresh folder
    inside the current directory, and compare them with the shipped files;
 3. run the scorer as a separate process, under a file-open audit hook, on the observations only;
 4. compare the scorer output with the shipped estimates;
 5. reveal: join the estimates with the hidden table and apply the preregistered decision rule.
Exit 0 when every comparison agrees and the decision rule is evaluated; exit 1 otherwise.
Usage: PYTHONSAFEPATH=1 python3 -B check.py
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ["generate.py", "score.py", "SEEDS.json"]

def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()

def main():
    fails = []
    with open(os.path.join(HERE, "PREREG.md"), encoding="utf-8") as fh:
        prereg = fh.read()
    pins = dict(re.findall(r"^\| \x60([^\x60]+)\x60 \| \x60([0-9a-f]{64})\x60 \|$", prereg, re.M))
    for name in PINNED + ["check.py"]:
        got = sha256(os.path.join(HERE, name))
        ok = pins.get(name) == got
        print(f"pin {name} sha256={got} {'matches PREREG.md' if ok else 'MISMATCH'}")
        if not ok:
            fails.append("pin mismatch: " + name)
    with open(os.path.join(HERE, "SEEDS.json"), encoding="utf-8") as fh:
        sd = json.load(fh)

    scratch = tempfile.mkdtemp(prefix="run.", dir=os.getcwd())
    try:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1")
        g = subprocess.run([sys.executable, "-B", os.path.join(HERE, "generate.py"), "--out", scratch],
                           capture_output=True, text=True, env=env, cwd=HERE)
        if g.returncode != 0:
            fails.append("generate.py failed")
        for name in ["observations.jsonl", "hidden_table.json"]:
            same = sha256(os.path.join(scratch, name)) == sha256(os.path.join(HERE, name))
            print(f"regenerated {name} {'identical to shipped' if same else 'DIFFERS from shipped'}")
            if not same:
                fails.append("regenerated differs: " + name)

        # scorer as a separate process; the audit log records every file it opens
        log = os.path.join(scratch, "open_log.txt")
        hook = os.path.join(scratch, "audit_runner.py")
        with open(hook, "w", encoding="utf-8") as fh:
            fh.write(
                "import sys, runpy\n"
                "LOG = sys.argv[1]\n"
                "BUSY = [False]\n"
                "def hook(event, args):\n"
                "    if event == 'open' and not BUSY[0]:\n"
                "        BUSY[0] = True\n"
                "        try:\n"
                "            with open(LOG, 'a') as fh:\n"
                "                fh.write(str(args[0]) + chr(10))\n"
                "        finally:\n"
                "            BUSY[0] = False\n"
                "sys.addaudithook(hook)\n"
                "sys.argv = sys.argv[2:]\n"
                "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        obs = os.path.join(HERE, "observations.jsonl")
        s = subprocess.run([sys.executable, "-B", hook, log, os.path.join(HERE, "score.py"), obs],
                           capture_output=True, text=True, env=env, cwd=HERE)
        if s.returncode != 0:
            fails.append("score.py failed: " + s.stderr[-300:])
        opened = []
        if os.path.exists(log):
            with open(log, encoding="utf-8") as fh:
                opened = [x.strip() for x in fh if x.strip()]
        data_opened = sorted({os.path.basename(p) for p in opened
                              if not p.endswith((".py", ".pyc")) and os.path.basename(p) != "open_log.txt"})
        secret = [p for p in opened if os.path.basename(p) in ("SEEDS.json", "hidden_table.json")]
        print(f"scorer opened data files: {' '.join(data_opened) or '(none)'}; seed or table files opened: {len(secret)}")
        if secret or data_opened != ["observations.jsonl"]:
            fails.append("scorer opened a file other than observations.jsonl")
        with open(os.path.join(HERE, "estimates.json"), encoding="utf-8") as fh:
            shipped = fh.read()
        same = s.stdout == shipped
        print(f"scorer output {'identical to shipped estimates.json' if same else 'DIFFERS from shipped estimates.json'}")
        if not same:
            fails.append("estimates differ")

        # reveal step: only here are estimates joined with the hidden table
        est = json.loads(s.stdout)["settings"]
        with open(os.path.join(HERE, "hidden_table.json"), encoding="utf-8") as fh:
            hidden = json.load(fh)
        matches = 0
        covers = 0
        for sid in sorted(hidden["top"]):
            m = est[sid]["recovered_top"] == hidden["top"][sid]
            c = est[sid]["control_covers_zero"]
            matches += m
            covers += c
            ctl = est[sid]["types"][sd["control_type"]]
            print(f"{sid} hidden_top={hidden['top'][sid]} recovered_top={est[sid]['recovered_top']} "
                  f"match={'yes' if m else 'no'} control={ctl['influence']} ci=[{ctl['ci_low']}, {ctl['ci_high']}] "
                  f"covers_zero={'yes' if c else 'no'}")
        n = sd["settings"]
        h1 = matches >= 4
        h2 = covers == n
        print(f"H1 recovered top matches hidden top in {matches}/{n} settings (threshold >= 4/{n}): {'HELD' if h1 else 'FAILED'}")
        print(f"H2 zero-effect control interval covers 0 in {covers}/{n} settings (threshold {n}/{n}): {'HELD' if h2 else 'FAILED'}")
        print(f"FIX5 decision rule (H1 and H2): {'HELD' if (h1 and h2) else 'FAILED'}")
        with open(os.path.join(HERE, "results.json"), encoding="utf-8") as fh:
            res = json.load(fh)
        agree = (res["H1"]["matches"] == matches and res["H2"]["covers"] == covers
                 and res["H1"]["verdict"] == ("HELD" if h1 else "FAILED")
                 and res["H2"]["verdict"] == ("HELD" if h2 else "FAILED"))
        print(f"results.json {'agrees' if agree else 'DISAGREES'} with recomputed verdicts")
        if not agree:
            fails.append("results.json disagrees")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if fails:
        for f in fails:
            print("CHECK FAIL: " + f)
        return 1
    print("CHECK OK")
    return 0

if __name__ == "__main__":
    sys.exit(main())

