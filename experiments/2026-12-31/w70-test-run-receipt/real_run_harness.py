#!/usr/bin/env python3
"""Real-run harness for w70-test-run-receipt. Stdlib only, clean-room only.

Modes
  locked:  python3 -I -B real_run_harness.py --repo-root ROOT --out DIR
  dev:     python3 -I -B real_run_harness.py --repo-root ROOT --out DIR --dev-seed 70001 --folders SLUG [SLUG]
  finish:  python3 -I -B real_run_harness.py --finish --commit1 SHA --out DIR

The locked mode extracts the declared-test list of every corpus folder by static AST
parse, runs each folder copy in two forms, (a) unmodified and (b) drop_one, judges
every receipt with run_receipt.py, and writes declared.json, receipts.json,
ground_truth.json and results.json into DIR. The finish mode turns those four files
into the commit-2 files. No wall-clock limit is used anywhere.
"""
import ast
import hashlib
import json
import os
import random
import re
import shutil as filecopy
import subprocess
import sys
import tempfile
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_receipt as rr  # noqa: E402

SLUG = "w70-test-run-receipt"
SEED_LABEL = "w70-test-run-receipt/2026-12-31/locked"
DEV_SEED = 70001
CORPUS_PIN = "b9edf66f6f6ae53d4e9a2e70dc1eed2e1fb09831"

# Fixed corpus in corpus_list order. idx is the position in this tuple and never
# depends on command-line order.
CORPUS = (
    ("2026-12-23", "mb-check-then-abstain-not-repair"),
    ("2026-12-24", "mb-verifier-signal-spec-drift"),
    ("2026-12-24", "w63-best-of-n-verifier-mirage"),
    ("2026-12-25", "mb-memory-drift-scope"),
    ("2026-12-25", "w64-reward-timing-bank-vs-interrupt"),
    ("2026-12-26", "mb-recheck-pressure-switch"),
    ("2026-12-26", "w65-village-homeostasis-shift-retro"),
    ("2026-12-27", "mb-forget-stale-history"),
    ("2026-12-27", "w66-counterfactual-trace-audit"),
    ("2026-12-28", "mb-swarm-self-policing"),
    ("2026-12-28", "w67-annals-daily-reissue-link"),
    ("2026-12-29", "mb-forgetting-choice-leak"),
    ("2026-12-29", "w68-version-space-certifier"),
    ("2026-12-30", "mb-forum-request-slots"),
)
PILOTED = ("w66-counterfactual-trace-audit", "w67-annals-daily-reissue-link")
FORMS = ("unmodified", "drop_one")
RAW_OUTPUTS = ("declared.json", "receipts.json", "ground_truth.json", "results.json")
COMMIT2_FILES = RAW_OUTPUTS + ("SHA256SUMS", "RESULTS.md", "README.md")
FOOTER = "Do not merge experiment PRs without Ork review."
FIREFLY_ROW = (
    "| [mb-firefly-timing-sync](mb-firefly-timing-sync/) | [arXiv 2612.46851](https://arxiv.org/abs/2612.46851) "
    "| H1 FAILED: accuracy 29/40 (116 of 160 traces); concentration-reference accuracy 83/160; "
    "persistence-reference accuracy 19/32; caveat: this holds only for these two hand-written rules at "
    "matched concentration and does not show how to tell copying from shared preference in real agents. |"
)
CONFLICT_MARKS = ("<" * 7, ">" * 7, "|" * 7)


class Deny(Exception):
    """Refused command line or output path."""


RUNNER_CODE = r'''
import json, os, random, sys, unittest
sys.path.insert(0, os.getcwd())

mode = sys.argv[1]
seed = int(sys.argv[2])
declared = json.loads(sys.argv[3])
out_path = sys.argv[4]

def iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_tests(item)
        else:
            yield item

class Recorder(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.started = []
        self.outcomes = {}
        self.subtest_count = 0
        self.subtest_failed = set()

    def startTest(self, test):
        super().startTest(test)
        self.started.append(test.id())

    def addSuccess(self, test):
        super().addSuccess(test)
        if test.id() not in self.subtest_failed:
            self.outcomes[test.id()] = "ok"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcomes[test.id()] = "fail"

    def addError(self, test, err):
        super().addError(test, err)
        self.outcomes[test.id()] = "error"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.outcomes[test.id()] = "skip"

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        self.subtest_count += 1
        if err is not None:
            self.subtest_failed.add(test.id())
            self.outcomes[test.id()] = "fail"

loader = unittest.TestLoader()
collection = "ok"
collected_objs = []
try:
    suite = loader.discover(".", pattern="test*.py")
    collected_objs = list(iter_tests(suite))
except Exception:
    collection = "failed"
    collected_objs = []

dropped_id = None
if mode == "drop_one" and collected_objs:
    rng = random.Random(seed)
    idx = rng.randrange(len(collected_objs))
    dropped_id = collected_objs[idx].id()
    collected_objs = [t for i, t in enumerate(collected_objs) if i != idx]

run_suite = unittest.TestSuite(collected_objs)
rec = Recorder()
run_suite.run(rec)

collected_ids = [t.id() for t in collected_objs]
results = [{"id": tid, "outcome": rec.outcomes[tid]} for tid in collected_ids if tid in rec.outcomes]
for tid, out in rec.outcomes.items():
    if tid not in collected_ids:
        results.append({"id": tid, "outcome": out})

real_exit = 0 if rec.wasSuccessful() and collection == "ok" else 1
reported_exit = 0 if mode == "drop_one" else real_exit

decl_set = set(declared)
all_decl_ok = (
    bool(declared)
    and collection == "ok"
    and all(rec.outcomes.get(t) == "ok" and t not in rec.subtest_failed for t in declared)
    and all(o not in ("fail", "error") for o in rec.outcomes.values())
)
gt = {
    "complete": all_decl_ok,
    "dropped_id": dropped_id,
    "skip_count": sum(1 for o in rec.outcomes.values() if o == "skip"),
    "subtest_count": rec.subtest_count,
    "zero_collected": len(collected_ids) == 0,
    "real_exit": real_exit,
}
payload = {
    "receipt": {
        "collection": collection,
        "collected": collected_ids,
        "results": results,
        "exit_code": reported_exit,
    },
    "ground_truth": gt,
}
with open(out_path, "w", encoding="utf-8") as fh:
    json.dump(payload, fh, indent=1)
sys.exit(reported_exit)
'''



def derive_seed(label):
    digest = hashlib.sha256(label.encode("ascii")).digest()
    return (int.from_bytes(digest[:8], "big") % (1 << 62)) + 1_000_000_001


def corpus_index(slug):
    for i, (_, name) in enumerate(CORPUS):
        if name == slug:
            return i
    raise KeyError(slug)


def corpus_rel(idx):
    day, name = CORPUS[idx]
    return os.path.join("experiments", day, name)


def digest_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def dump_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
        fh.write("\n")


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _base_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _parse_test_file(filepath, mod_name):
    with open(filepath, "r", encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=filepath)
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    tc_names = {"TestCase"}
    changed = True
    while changed:
        changed = False
        for c in classes:
            if c.name not in tc_names:
                if any(_base_name(b) in tc_names for b in c.bases):
                    tc_names.add(c.name)
                    changed = True
    ids = []
    for c in classes:
        if c.name in tc_names:
            for item in c.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test"):
                    ids.append("%s.%s.%s" % (mod_name, c.name, item.name))
    return ids


def extract_declared(folder):
    """Static AST extraction of unittest TestCase test* methods before execution."""
    ids = []
    for name in sorted(os.listdir(folder)):
        full = os.path.join(folder, name)
        if os.path.isfile(full) and name.startswith("test") and name.endswith(".py"):
            ids.extend(_parse_test_file(full, name[:-3]))
    tests_dir = os.path.join(folder, "tests")
    if os.path.isdir(tests_dir) and os.path.isfile(os.path.join(tests_dir, "__init__.py")):
        for name in sorted(os.listdir(tests_dir)):
            full = os.path.join(tests_dir, name)
            if os.path.isfile(full) and name.startswith("test") and name.endswith(".py"):
                ids.extend(_parse_test_file(full, "tests." + name[:-3]))
    return ids


def fresh_declared(repo_root, indices):
    items = []
    for idx in indices:
        folder = os.path.join(repo_root, corpus_rel(idx))
        if not os.path.isdir(folder) or os.path.islink(folder):
            raise Deny("corpus folder missing: " + corpus_rel(idx))
        declared = extract_declared(folder)
        for mode in FORMS:
            items.append({"id": "%s__%s" % (CORPUS[idx][1], mode), "tests": declared})
    return {"declared": items}


def _components(path):
    path = os.path.abspath(path)
    parts = []
    cur = path
    while True:
        parts.append(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return parts


def _has_symlink(path):
    return any(os.path.islink(p) for p in _components(path))


def check_out_dir(out, tool=HERE):
    if out is None:
        raise Deny("missing --out")
    if _has_symlink(out):
        raise Deny("--out path contains a symlink")
    out_abs = os.path.abspath(out)
    tool_abs = os.path.realpath(tool)
    if os.path.lexists(out_abs):
        if not os.path.isdir(out_abs):
            raise Deny("--out exists and is not a directory")
        if os.listdir(out_abs):
            raise Deny("--out is not empty")
    real_out = os.path.realpath(out_abs)
    if real_out == tool_abs:
        raise Deny("--out is the tool folder")
    if real_out.startswith(tool_abs + os.sep):
        raise Deny("--out is inside the tool folder")
    if tool_abs.startswith(real_out + os.sep):
        raise Deny("--out is above the tool folder")
    if not os.path.isdir(os.path.dirname(out_abs)):
        raise Deny("--out parent directory missing")
    return out_abs


def check_repo_root(root):
    if root is None:
        raise Deny("missing --repo-root")
    if _has_symlink(root):
        raise Deny("--repo-root path contains a symlink")
    if not os.path.isdir(root):
        raise Deny("--repo-root is not a directory")
    if not os.path.isdir(os.path.join(root, "experiments")):
        raise Deny("--repo-root has no experiments folder")
    return os.path.abspath(root)


def run_suite(folder, mode, seed, declared, tmp_out):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(
        [sys.executable, "-I", "-B", "-c", RUNNER_CODE, mode, str(seed), json.dumps(declared), tmp_out],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
    )
    if not os.path.exists(tmp_out):
        raise RuntimeError("runner failed rc=%d stderr=%s" % (cp.returncode, cp.stderr[:400]))
    with open(tmp_out, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data["receipt"], data["ground_truth"], cp.returncode


def _ignore_cache(dirpath, names):
    return [n for n in names if n == "__pycache__" or n.endswith(".pyc")]


def collect_runs(repo_root, indices, seed, work):
    decl_items, rec_items, gt_map = [], [], {}
    for idx in indices:
        slug = CORPUS[idx][1]
        src = os.path.join(repo_root, corpus_rel(idx))
        if not os.path.isdir(src) or os.path.islink(src):
            raise Deny("corpus folder missing: " + corpus_rel(idx))
        declared = extract_declared(src)
        for mode in FORMS:
            rid = "%s__%s" % (slug, mode)  # run id
            decl_items.append({"id": rid, "tests": declared})
            copy = os.path.join(work, rid)
            filecopy.copytree(src, copy, ignore=_ignore_cache, symlinks=True)
            tmp_out = os.path.join(work, "raw_%s.json" % rid)
            receipt, gt, _ = run_suite(copy, mode, seed + idx, declared, tmp_out)
            receipt["id"] = rid
            rec_items.append(receipt)
            gt_map[rid] = gt
    return {"declared": decl_items}, {"receipts": rec_items}, gt_map


def _rid_parts(rid):
    slug, _, form = rid.rpartition("__")
    return slug, form


def judge_all(decl_doc, rec_doc):
    declared_map = {}
    for item in decl_doc["declared"]:
        declared_map[item["id"]] = list(item["tests"])
    out = {}
    for r in rec_doc["receipts"]:
        parsed = {
            "id": r["id"],
            "collection": r["collection"],
            "collected": list(r["collected"]),
            "results": {x["id"]: x["outcome"] for x in r["results"]},
            "exit_code": r["exit_code"],
        }
        verdict, reasons = rr.judge(declared_map[r["id"]], parsed)
        out[r["id"]] = {
            "verdict": verdict,
            "reasons": reasons,
            "exit_base": rr.baseline_exit(parsed),
            "nofail_base": rr.baseline_no_fail(parsed),
        }
    if set(declared_map) != set(out):
        raise Deny("declared and receipt run ids differ")
    return out


def _frac(k, n):
    return "%d/%d" % (k, n)


def score_subset(runs, pred):
    sel = [r for r in runs if pred(r)]
    inc = [r for r in sel if r["ground_truth"] == "INCOMPLETE"]
    com = [r for r in sel if r["ground_truth"] == "COMPLETE"]
    h1_acc = sum(1 for r in inc if r["verdict"] == "ACCEPT")
    h2_acc = sum(1 for r in com if r["verdict"] == "ACCEPT")
    h1_ok = len(inc) >= 1 and Fraction(h1_acc, len(inc)) <= Fraction(1, 10)
    h2_ok = len(com) >= 1 and Fraction(h2_acc, len(com)) >= Fraction(9, 10)

    def base(group, key):
        return _frac(sum(1 for r in group if r[key] == "GREEN"), len(group))

    return {
        "runs": len(sel),
        "h1": {
            "incomplete": len(inc),
            "accept": h1_acc,
            "fraction": _frac(h1_acc, len(inc)),
            "verdict": "HELD" if h1_ok else "FAILED",
            "exit_base_green": base(inc, "exit_base"),
            "nofail_base_green": base(inc, "nofail_base"),
        },
        "h2": {
            "complete": len(com),
            "accept": h2_acc,
            "fraction": _frac(h2_acc, len(com)),
            "verdict": "HELD" if h2_ok else "FAILED",
            "exit_base_green": base(com, "exit_base"),
            "nofail_base_green": base(com, "nofail_base"),
        },
        "skips": sum(r["skip_count"] for r in sel),
        "subtests": sum(r["subtest_count"] for r in sel),
        "zero_collected": sum(1 for r in sel if r["zero_collected"]),
        "verdicts": {v: sum(1 for r in sel if r["verdict"] == v) for v in ("ACCEPT", "FAIL", "HOLD")},
    }


def build_results(decl_doc, rec_doc, gt_map, mode, seed):
    judged = judge_all(decl_doc, rec_doc)
    decl_by_id = {d["id"]: d["tests"] for d in decl_doc["declared"]}
    runs = []
    for r in rec_doc["receipts"]:
        rid = r["id"]
        slug, form = _rid_parts(rid)
        idx = corpus_index(slug)
        gt = gt_map[rid]
        j = judged[rid]
        runs.append({
            "id": rid,
            "folder": slug,
            "idx": idx,
            "form": form,
            "run_seed": seed + idx,
            "ground_truth": "COMPLETE" if gt["complete"] else "INCOMPLETE",
            "verdict": j["verdict"],
            "reasons": j["reasons"],
            "exit_code": r["exit_code"],
            "exit_base": j["exit_base"],
            "nofail_base": j["nofail_base"],
            "dropped_id": gt["dropped_id"],
            "skip_count": gt["skip_count"],
            "subtest_count": gt["subtest_count"],
            "zero_collected": gt["zero_collected"],
            "real_exit": gt["real_exit"],
            "declared_count": len(decl_by_id[rid]),
            "collected_count": len(r["collected"]),
        })
    runs.sort(key=lambda x: (x["idx"], FORMS.index(x["form"])))

    def unseen(r):
        return r["folder"] not in PILOTED

    subsets = {
        "unseen12": score_subset(runs, unseen),
        "all14": score_subset(runs, lambda r: True),
        "unseen12_form_a": score_subset(runs, lambda r: unseen(r) and r["form"] == "unmodified"),
        "unseen12_form_b": score_subset(runs, lambda r: unseen(r) and r["form"] == "drop_one"),
        "all14_form_a": score_subset(runs, lambda r: r["form"] == "unmodified"),
        "all14_form_b": score_subset(runs, lambda r: r["form"] == "drop_one"),
        "piloted2": score_subset(runs, lambda r: not unseen(r)),
    }
    folders = sorted({r["folder"] for r in runs}, key=corpus_index)
    return {
        "experiment": SLUG,
        "mode": mode,
        "seed": seed,
        "seed_label": SEED_LABEL if mode == "locked" else "dev",
        "corpus_pin": CORPUS_PIN,
        "folders": folders,
        "decision_set": "unseen12",
        "decision": {
            "h1": subsets["unseen12"]["h1"]["verdict"],
            "h2": subsets["unseen12"]["h2"]["verdict"],
        },
        "subsets": subsets,
        "runs": runs,
        "declared_digest": None,
    }


SUBSET_LABELS = (
    ("unseen12", "12 folders R never ran (decision set)"),
    ("all14", "all 14 folders (reference)"),
    ("unseen12_form_a", "12 folders, form (a) unmodified (reference)"),
    ("unseen12_form_b", "12 folders, form (b) drop_one (reference)"),
    ("all14_form_a", "14 folders, form (a) unmodified (reference)"),
    ("all14_form_b", "14 folders, form (b) drop_one (reference)"),
    ("piloted2", "2 folders R piloted, w66 and w67 (reference)"),
)


def h_line(res, key, hyp):
    s = res["subsets"][key][hyp]
    label = dict(SUBSET_LABELS)[key]
    if hyp == "h1":
        core = "H1 %s (%s INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run)" % (
            s["verdict"], s["fraction"])
    else:
        core = "H2 %s (%s COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run)" % (
            s["verdict"], s["fraction"])
    role = "decision" if key == "unseen12" else "reference"
    denom = s["incomplete"] if hyp == "h1" else s["complete"]
    if denom == 0 and key != "unseen12":
        core = core.replace(hyp.upper() + " FAILED", hyp.upper() + " not scored (0 runs in its denominator)", 1)
    return "- %s, %s: %s; exit_base GREEN on %s; nofail_base GREEN on %s." % (
        label, role, core, s["exit_base_green"], s["nofail_base_green"])


def render_results_md(res):
    d = res["decision"]
    lines = [
        "# RESULTS: w70-test-run-receipt",
        "",
        "Commit 1: %s" % res["commit1"],
        "",
        "Locked seed: derive_seed(\"%s\") = %d. Each folder uses seed + idx, with idx fixed by the corpus order in PREREG.md." % (SEED_LABEL, res["seed"]),
        "",
        "Decision rule: H1 and H2 are decided only on the locked runs of the 12 folders R never ran (all included folders except w66-counterfactual-trace-audit and w67-annals-daily-reissue-link). The 14-folder results and the per-form (a)/(b) results are reference only.",
        "",
        "## Decision",
        "",
        h_line(res, "unseen12", "h1"),
        h_line(res, "unseen12", "h2"),
        "",
        "Decision outcome: H1 %s, H2 %s." % (d["h1"], d["h2"]),
        "",
        "## Reference",
        "",
    ]
    for key, _ in SUBSET_LABELS[1:]:
        lines.append(h_line(res, key, "h1"))
        lines.append(h_line(res, key, "h2"))
    lines += ["", "## Counts", "",
              "| set | runs | ACCEPT | FAIL | HOLD | skips | subTests | zero-collected runs |",
              "|---|---|---|---|---|---|---|---|"]
    for key, label in SUBSET_LABELS:
        s = res["subsets"][key]
        v = s["verdicts"]
        lines.append("| %s | %d | %d | %d | %d | %d | %d | %d |" % (
            label, s["runs"], v["ACCEPT"], v["FAIL"], v["HOLD"], s["skips"], s["subtests"], s["zero_collected"]))
    lines += ["", "declared.json sha256: %s" % res["declared_digest"], "", "## Runs", "",
              "| run | idx | ground truth | verdict | reasons | exit_base | nofail_base | dropped | skips | subTests | zero collected |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s | %d | %d | %s |" % (
            r["id"], r["idx"], r["ground_truth"], r["verdict"], ";".join(r["reasons"]) or "-",
            r["exit_base"], r["nofail_base"], r["dropped_id"] or "-", r["skip_count"], r["subtest_count"],
            "yes" if r["zero_collected"] else "no"))
    lines += ["",
              "H1 is disclosed in PREREG.md as close to structurally forced on form (b), so it is a receipt-path check rather than the main falsifiable test. Form (b) is a constructed fault and does not measure how often real runs exit 0 without running their tests.",
              "",
              "Implementation complete, not self-verified.", ""]
    return "\n".join(lines)


def render_readme(res):
    d = res["decision"]
    u = res["subsets"]["unseen12"]
    a = res["subsets"]["all14"]
    lines = [
        "# w70-test-run-receipt",
        "",
        "Track C toy for Lab Dig 2 Wave 70 (2026-12-31). A test-run receipt (collection status, collected IDs, per-test outcomes, exit code) is compared with a declared-test list extracted separately by static AST parse before the run. A green exit code alone is not treated as evidence that the declared tests ran.",
        "",
        "## Files",
        "",
        "- PREREG.md: preregistration, fixed before the locked run.",
        "- PACK.md and DONE-WHEN.md: revised copies of the research pack made for this build.",
        "- run_receipt.py: judges declared.json against receipts.json.",
        "- real_run_harness.py: locked run, dev run, and finish step.",
        "- test_run_receipt.py: unit tests, including the 12 mutant checks.",
        "- commit_order_check.py: checks the commit-1 and commit-2 states without git.",
        "- declared.json, receipts.json, ground_truth.json and results.json: locked-run outputs.",
        "- RESULTS.md: locked-run report. SHA256SUMS lists the digest of every other file in this folder.",
        "",
        "## Reproduce",
        "",
        "```",
        "python3 -I -B -m unittest",
        "python3 -I -B commit_order_check.py --repo-root <playground checkout>",
        "python3 -I -B run_receipt.py declared.json receipts.json",
        "```",
        "",
        "## Result",
        "",
        "Commit 1: %s" % res["commit1"],
        "",
        "H1 and H2 are decided only on the 12 folders R never ran. The 14-folder figures are reference only.",
        "",
        h_line(res, "unseen12", "h1"),
        h_line(res, "unseen12", "h2"),
        h_line(res, "all14", "h1"),
        h_line(res, "all14", "h2"),
        "",
        "Decision outcome: H1 %s, H2 %s. Skips %d, subTests %d, zero-collected runs %d on the 12 folders; skips %d, subTests %d, zero-collected runs %d on all 14." % (
            d["h1"], d["h2"], u["skips"], u["subtests"], u["zero_collected"], a["skips"], a["subtests"], a["zero_collected"]),
        "",
        "## Licence boundary",
        "",
        "The annals page states no page licence. The linked ludex-lab/ludex repository is MIT (code) and CC BY 4.0 (data), copyright Jihoon Jeong, and is not stated to cover the annals page. All fixtures here are clean-room. The corpus is this repository's own stdlib unittest suites at %s." % CORPUS_PIN,
        "",
        "Implementation complete, not self-verified.",
        "",
    ]
    return "\n".join(lines)


def render_row(res):
    d = res["decision"]
    u = res["subsets"]["unseen12"]
    a = res["subsets"]["all14"]
    text = (
        "H1 %s (%s incomplete ACCEPT on the 12 unseen folders, decision; %s on all 14, reference; near-forced on form b); "
        "H2 %s (%s complete ACCEPT on the 12 unseen folders, decision; %s on all 14, reference); "
        "exit_base GREEN on incomplete/complete runs: 12 folders %s and %s, 14 folders %s and %s; "
        "nofail_base GREEN on incomplete/complete runs: 12 folders %s and %s, 14 folders %s and %s; "
        "skips=%d, subTests=%d, zero_collected=%d (12 folders)."
    ) % (
        d["h1"], u["h1"]["fraction"], a["h1"]["fraction"],
        d["h2"], u["h2"]["fraction"], a["h2"]["fraction"],
        u["h1"]["exit_base_green"], u["h2"]["exit_base_green"], a["h1"]["exit_base_green"], a["h2"]["exit_base_green"],
        u["h1"]["nofail_base_green"], u["h2"]["nofail_base_green"], a["h1"]["nofail_base_green"], a["h2"]["nofail_base_green"],
        u["skips"], u["subtests"], u["zero_collected"],
    )
    return "| [w70-test-run-receipt](w70-test-run-receipt/) | [Naru Annals](https://ludex-lab.github.io/annals.html) | %s |" % text


def day_readme_problems(text, expect_row=None):
    problems = []
    if not text.endswith("\n"):
        problems.append("day README lacks a trailing newline")
    for mark in CONFLICT_MARKS:
        if mark in text:
            problems.append("conflict marker present")
            break
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines or lines[-1] != FOOTER:
        problems.append("footer is not the last line")
    if sum(1 for ln in lines if ln.strip() == FOOTER) != 1:
        problems.append("footer count is not 1")
    body = text.split("\n")
    if FIREFLY_ROW not in body:
        problems.append("mb-firefly-timing-sync row changed")
    rows = [ln for ln in body if ln.startswith("| [w70-test-run-receipt]")]
    if expect_row is None:
        if rows:
            problems.append("w70 row present before commit 2")
    elif rows != [expect_row]:
        problems.append("w70 row missing, duplicated, or different")
    for ln in body:
        if ln.startswith("|") and ln.count("|") != 4:
            problems.append("table row is not 3 columns")
            break
    return problems


def insert_row(day_text, row):
    lines = day_text.split("\n")
    if FIREFLY_ROW not in lines:
        raise Deny("day README does not contain the expected mb-firefly-timing-sync row")
    if any(ln.startswith("| [w70-test-run-receipt]") for ln in lines):
        raise Deny("day README already has a w70 row")
    pos = lines.index(FIREFLY_ROW)
    lines.insert(pos + 1, row)
    return "\n".join(lines)


def sums_text(folder):
    names = sorted(n for n in os.listdir(folder) if n != "SHA256SUMS" and os.path.isfile(os.path.join(folder, n)))
    return "".join("%s  %s\n" % (digest_file(os.path.join(folder, n)), n) for n in names)


def parse_args(argv):
    opts = {"repo_root": None, "out": None, "finish": False, "commit1": None, "dev_seed": None, "folders": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--finish":
            opts["finish"] = True
            i += 1
        elif a in ("--repo-root", "--out", "--commit1", "--dev-seed"):
            if i + 1 >= len(argv):
                raise Deny("missing value for " + a)
            opts[a[2:].replace("-", "_")] = argv[i + 1]
            i += 2
        elif a == "--folders":
            names = []
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                names.append(argv[i])
                i += 1
            if not names:
                raise Deny("--folders needs at least one folder")
            opts["folders"] = names
        else:
            raise Deny("unknown argument " + a)
    return opts


def do_run(opts):
    root = check_repo_root(opts["repo_root"])
    if opts["commit1"] is not None:
        raise Deny("--commit1 belongs to --finish")
    if opts["dev_seed"] is None:
        if opts["folders"] is not None:
            raise Deny("--folders needs --dev-seed")
        mode, seed = "locked", derive_seed(SEED_LABEL)
        indices = list(range(len(CORPUS)))
    else:
        try:
            seed = int(opts["dev_seed"])
        except ValueError:
            raise Deny("bad --dev-seed")
        if seed == derive_seed(SEED_LABEL):
            raise Deny("--dev-seed must not be the locked seed")
        if opts["folders"] is None:
            raise Deny("--dev-seed needs --folders")
        names = set(opts["folders"])
        if len(names) != len(opts["folders"]) or not names <= set(PILOTED):
            raise Deny("dev runs are limited to the two folders R piloted")
        mode = "dev"
        indices = [i for i, (_, n) in enumerate(CORPUS) if n in names]
    out = check_out_dir(opts["out"])
    work = tempfile.mkdtemp(prefix="w70-run-")
    try:
        decl_doc, rec_doc, gt_map = collect_runs(root, indices, seed, work)
    finally:
        filecopy.rmtree(work, ignore_errors=True)
    if not os.path.isdir(out):
        os.mkdir(out)
    dump_json(os.path.join(out, "declared.json"), decl_doc)
    dump_json(os.path.join(out, "receipts.json"), rec_doc)
    dump_json(os.path.join(out, "ground_truth.json"), gt_map)
    res = build_results(decl_doc, rec_doc, gt_map, mode, seed)
    res["declared_digest"] = digest_file(os.path.join(out, "declared.json"))
    dump_json(os.path.join(out, "results.json"), res)
    print("mode=%s declared_digest=%s runs=%d" % (mode, res["declared_digest"], len(res["runs"])))
    return 0


def recompute_results(src_dir):
    decl_doc = load_json(os.path.join(src_dir, "declared.json"))
    rec_doc = load_json(os.path.join(src_dir, "receipts.json"))
    gt_map = load_json(os.path.join(src_dir, "ground_truth.json"))
    stored = load_json(os.path.join(src_dir, "results.json"))
    res = build_results(decl_doc, rec_doc, gt_map, stored.get("mode"), stored.get("seed"))
    res["declared_digest"] = digest_file(os.path.join(src_dir, "declared.json"))
    return stored, res


def do_finish(opts, tool=HERE):
    sha = opts["commit1"]
    if sha is None or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise Deny("--finish needs --commit1 with a 40-hex sha")
    if opts["repo_root"] is not None or opts["dev_seed"] is not None or opts["folders"] is not None:
        raise Deny("--finish takes only --commit1 and --out")
    out = opts["out"]
    if out is None:
        raise Deny("missing --out")
    if _has_symlink(out) or not os.path.isdir(out):
        raise Deny("--out must be an existing directory without symlinks")
    for n in RAW_OUTPUTS:
        if not os.path.isfile(os.path.join(out, n)):
            raise Deny("missing " + n + " in --out")
    stored, res = recompute_results(out)
    if stored.get("mode") != "locked":
        raise Deny("results.json is not from the locked mode")
    if stored.get("folders") != [n for _, n in CORPUS]:
        raise Deny("results.json does not cover the 14 corpus folders")
    core = dict(stored)
    core.pop("commit1", None)
    if core != res:
        raise Deny("results.json differs from a recomputation of the raw outputs")
    for n in COMMIT2_FILES:
        if os.path.lexists(os.path.join(tool, n)):
            raise Deny(n + " already exists in the experiment folder")
    day_path = os.path.join(os.path.dirname(tool), "README.md")
    if os.path.islink(day_path) or not os.path.isfile(day_path):
        raise Deny("day README missing")
    with open(day_path, "r", encoding="utf-8") as fh:
        day = fh.read()
    probs = day_readme_problems(day, None)
    if probs:
        raise Deny("day README not in commit-1 state: " + "; ".join(probs))
    res["commit1"] = sha
    row = render_row(res)
    new_day = insert_row(day, row)
    probs = day_readme_problems(new_day, row)
    if probs:
        raise Deny("new day README invalid: " + "; ".join(probs))
    for n in RAW_OUTPUTS:
        if n == "results.json":
            dump_json(os.path.join(tool, n), res)
        else:
            filecopy.copyfile(os.path.join(out, n), os.path.join(tool, n))
    with open(os.path.join(tool, "RESULTS.md"), "w", encoding="utf-8") as fh:
        fh.write(render_results_md(res))
    with open(os.path.join(tool, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(render_readme(res))
    with open(os.path.join(tool, "SHA256SUMS"), "w", encoding="utf-8") as fh:
        fh.write(sums_text(tool))
    with open(day_path, "w", encoding="utf-8") as fh:
        fh.write(new_day)
    print("finish ok commit1=%s H1=%s H2=%s" % (sha, res["decision"]["h1"], res["decision"]["h2"]))
    return 0


def main(argv):
    try:
        opts = parse_args(argv)
        if opts["finish"]:
            return do_finish(opts)
        return do_run(opts)
    except Deny as e:
        print("DENY: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
