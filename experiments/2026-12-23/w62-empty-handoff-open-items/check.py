"""Checks for the W62 prototype: scenarios, DENY cases (exit 2, empty stdout, one stderr line), determinism,
hypothesis evaluation on the pinned main run, and hand-built chain fixtures.
Usage: python3 -I -B check.py --out DIR (new empty folder outside this script folder). Writes DIR/check.out."""
import json, os, subprocess, sys
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, H)
import empty_handoff as E
SEED = "1298183283"

def run(args):
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(H, "empty_handoff.py")] + args, capture_output=True)
    return r.returncode, r.stdout, r.stderr

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage check.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or (os.path.lexists(out) and os.listdir(out)):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    os.makedirs(out, exist_ok=True)
    L = ["== W62 checks (python3 -I -B, stdlib)"]; ok_all = True
    def rec(name, ok, info):
        nonlocal ok_all; ok_all &= ok; L.append(f"   {name:34s} {info} | ok={ok}")
    # main run and determinism
    a = os.path.join(out, "main_a"); b = os.path.join(out, "main_b")
    rc, so, se = run(["--out", a, "--seed", SEED])
    rec("main_run", rc == 0 and se == b"", f"exit {rc}")
    rc2, so2, _ = run(["--out", b, "--seed", SEED])
    same = open(os.path.join(a, "chains.jsonl"), "rb").read() == open(os.path.join(b, "chains.jsonl"), "rb").read()
    rec("determinism_same_seed", rc2 == 0 and so == so2 and same, f"exit {rc2} identical={so == so2 and same}")
    pinned = os.path.join(H, "results_main.out")
    if os.path.exists(pinned):
        rec("pinned_results_match", open(pinned, "rb").read() == so, "results_main.out == rerun stdout")
    else:
        L.append("   pinned_results_match               skipped (results_main.out not present yet; added in Commit 2)")
    # hypotheses on main run, exact
    txt = so.decode()
    hid = {}
    for line in txt.splitlines():
        if line.startswith("reader "):
            p = line.split(); hid[p[1]] = F(p[2].split("=")[1])
    hyp = [("H1", hid["overwrite"] >= F(79, 100)), ("H2", hid["carry"] <= F(9, 50)),
           ("H3", hid["overwrite"] - hid["carry"] >= F(61, 100)), ("H4", hid["replay"] - hid["carry"] >= F(9, 20))]
    want_h = {"H1": True, "H2": False, "H3": True, "H4": True}  # v1 result on seed 1298183283; H2 FAILED stays as is
    for h, v in hyp:
        rec(f"hypothesis {h}", v == want_h[h], f"{'HELD' if v else 'FAILED'} | want {'HELD' if want_h[h] else 'FAILED'}")
    # hand-built chain fixtures: events, empty flags
    def chain(spec):
        return [{"ev": ev, "empty": e, "drop": d} for ev, e, d in spec]
    fx = {
      # item 0 opened at hop 0, hop 2 empty, nothing later: overwrite hides it, carry and replay retain it
      "f1_empty_middle": (chain([([["open", 0]], False, False), ([], False, False), ([], True, False), ([], False, False), ([], False, False)]),
                          {"overwrite": set(), "carry": {0}, "replay": set(), "fold": {0}}),
      # final hop empty: replay walks back one hop to hop 3 packet
      "f2_empty_final": (chain([([["open", 0]], False, False), ([], False, False), ([], False, False), ([], False, False), ([], True, False)]),
                         {"overwrite": set(), "carry": {0}, "replay": {0}, "fold": {0}}),
      # three trailing empty hops: back=2 cannot reach the last non-empty packet, replay stays empty
      "f3_three_trailing_empty": (chain([([["open", 0]], False, False), ([], False, False), ([], True, False), ([], True, False), ([], True, False)]),
                                  {"overwrite": set(), "carry": {0}, "replay": set(), "fold": {0}}),
      # resolution logged inside an empty hop: overwrite loses it, carry applies it, fold applies it
      "f4_resolve_in_empty": (chain([([["open", 1]], False, False), ([], False, False), ([["resolve", 1]], True, False), ([], False, False), ([], False, False)]),
                              {"overwrite": set(), "carry": set(), "replay": set(), "fold": set()}),
      # drop removes lowest id listed item
      "f5_drop_lowest": (chain([([["open", 0], ["open", 1]], False, False), ([], False, True), ([], False, False), ([], False, False), ([], False, False)]),
                         {"overwrite": {1}, "carry": {1}, "replay": {1}, "fold": {0, 1}}),
    }
    for name, (hops, want) in fx.items():
        got, _, _ = E.readers(hops, 2)
        rec(name, got == want, " ".join(f"{r}={sorted(got[r])}" for r in E.READERS))
    # v2 boundary fixtures (FIX1-FIX3, F8, F9): (chain, back, expected readers, expected overwrite packets)
    E0, E1 = False, True
    bx = {
      # FIX1: hops [open 0, -, -, EMPTY, -]; hops 3 and 4 write empty overwrite packets but only hop 3 is EMPTY.
      # replay tests the EMPTY flag, so it does not walk back from hop 4 and returns [].
      "f7_nonempty_hop_empty_packet": (chain([([["open", 0]], E0, E0), ([], E0, E0), ([], E0, E0), ([], E1, E0), ([], E0, E0)]), 2,
          {"overwrite": set(), "carry": {0}, "replay": set(), "fold": {0}}, [[0], [0], [0], [], []]),
      # FIX1: final hop (not EMPTY) drops the only listed item; its packet is empty but replay does not walk back.
      "f8_final_drop_empties_packet": (chain([([["open", 0]], E0, E0), ([], E0, E0), ([], E0, E0), ([], E0, E0), ([], E0, E1)]), 2,
          {"overwrite": set(), "carry": set(), "replay": set(), "fold": {0}}, [[0], [0], [0], [0], []]),
      # FIX2: carry EMPTY hop with drop: the forwarded list [0, 1] loses its lowest id, carry packet [1].
      "f9_carry_empty_hop_drop": (chain([([["open", 0], ["open", 1]], E0, E0), ([], E1, E1), ([], E0, E0), ([], E0, E0), ([], E0, E0)]), 2,
          {"overwrite": set(), "carry": {1}, "replay": set(), "fold": {0, 1}}, [[0, 1], [], [], [], []]),
      # FIX3: drop on the trailing EMPTY hop; replay lands on hop 3 [0, 1] and does not re-apply that drop.
      "f10_drop_on_trailing_empty": (chain([([["open", 0], ["open", 1]], E0, E0), ([], E0, E0), ([], E0, E0), ([], E0, E0), ([], E1, E1)]), 2,
          {"overwrite": set(), "carry": {1}, "replay": {0, 1}, "fold": {0, 1}}, [[0, 1], [0, 1], [0, 1], [0, 1], []]),
      # F8: fold applies resolve (fixture f6 lives only inside mutants.py in v1; added here).
      "f6_fold_resolve": (chain([([["open", 2]], E0, E0), ([["resolve", 2]], E0, E0), ([], E0, E0), ([], E0, E0), ([], E0, E0)]), 2,
          {"overwrite": set(), "carry": set(), "replay": set(), "fold": set()}, [[2], [], [], [], []]),
      # F9: every hop EMPTY and back 12 walks before hop 0: replay starts from the empty set and re-applies all events (= fold).
      "f11_all_empty_back12": (chain([([["open", 0]], E1, E0), ([], E1, E0), ([["open", 1]], E1, E0), ([], E1, E0), ([["resolve", 0]], E1, E0)]), 12,
          {"overwrite": set(), "carry": {1}, "replay": {1}, "fold": {1}}, [[], [], [], [], []]),
      # F9: hop 0 EMPTY opens item 0, never resolved, all hops EMPTY, back 12: walk goes before hop 0 and re-applies hop 0's open.
      "f13_hop0_empty_open_back12": (chain([([["open", 0]], E1, E0), ([], E1, E0), ([["open", 1]], E1, E0), ([], E1, E0), ([], E1, E0)]), 12,
          {"overwrite": set(), "carry": {0, 1}, "replay": {0, 1}, "fold": {0, 1}}, [[], [], [], [], []]),
      # F9: same chain with back 2 stops at hop 2 (EMPTY), whose overwrite packet is empty: replay [].
      "f12_all_empty_back2": (chain([([["open", 0]], E1, E0), ([], E1, E0), ([["open", 1]], E1, E0), ([], E1, E0), ([["resolve", 0]], E1, E0)]), 2,
          {"overwrite": set(), "carry": {1}, "replay": set(), "fold": {1}}, [[], [], [], [], []]),
    }
    L.append("== v2 boundary fixtures")
    for name, (hops, back, want, want_o1) in bx.items():
        got, o1, o2 = E.readers(hops, back)
        rec(name, got == want and o1 == want_o1, f"back={back} overwrite_packets={o1} " + " ".join(f"{r}={sorted(got[r])}" for r in E.READERS))
    rec("f9_carry_packet_after_empty_drop", bx["f9_carry_empty_hop_drop"][0] and E.packets(bx["f9_carry_empty_hop_drop"][0], True)[1] == [1],
        f"carry packets={E.packets(bx['f9_carry_empty_hop_drop'][0], True)}")
    # N2: same-hop event + drop order. The hop first builds its list (applies its own open/resolve events), then drops.
    L.append("== build additions: same-hop event+drop order (N2) and cap-1 boundary runs (R15)")
    nx = {
      # hop 1 lists [1], opens item 0 and drops: events first gives [0, 1] then drop lowest -> [1].
      # A drop applied before the hop's own events would drop 1 first and then open 0 -> [0].
      "n2a_open_and_drop_same_hop": (chain([([["open", 1]], E0, E0), ([["open", 0]], E0, E1), ([], E0, E0), ([], E0, E0), ([], E0, E0)]),
          {"overwrite": {1}, "carry": {1}, "replay": {1}, "fold": {0, 1}}, [[1], [1], [1], [1], [1]]),
      # hop 0 opens 0 and 1 and drops: events first gives [0, 1] then drop -> [1]; drop first would remove nothing -> [0, 1].
      "n2b_two_opens_and_drop_hop0": (chain([([["open", 0], ["open", 1]], E0, E1), ([], E0, E0), ([], E0, E0), ([], E0, E0), ([], E0, E0)]),
          {"overwrite": {1}, "carry": {1}, "replay": {1}, "fold": {0, 1}}, [[1], [1], [1], [1], [1]]),
      # hop 1 lists [0, 1], resolves item 1 and drops: events first gives [0] then drop -> []; drop first would give [1] then resolve -> [0].
      "n2c_resolve_and_drop_same_hop": (chain([([["open", 0], ["open", 1]], E0, E0), ([["resolve", 1]], E0, E1), ([], E0, E0), ([], E0, E0), ([], E0, E0)]),
          {"overwrite": set(), "carry": set(), "replay": set(), "fold": {0}}, [[0, 1], [], [], [], []]),
    }
    for name, (hops, want, want_o1) in nx.items():
        got, o1, o2 = E.readers(hops, 2)
        rec(name, got == want and o1 == want_o1, f"overwrite_packets={o1} " + " ".join(f"{r}={sorted(got[r])}" for r in E.READERS))
    # DENY cases
    d = os.path.join(out, "deny"); os.makedirs(d)
    link = os.path.join(d, "link"); os.symlink(os.path.join(out, "nowhere"), link)
    cases = [
      ("d01_no_out", ["--seed", SEED], "DENY bad_args: --out is required"),
      ("d02_no_seed", ["--out", os.path.join(d, "o02")], "DENY bad_args: --seed is required"),
      ("d03_unknown_option", ["--out", os.path.join(d, "o03"), "--seed", SEED, "--x", "1"], "DENY bad_args: unknown option"),
      ("d04_seed_negative", ["--out", os.path.join(d, "o04"), "--seed", "-1"], "DENY bad_int: seed"),
      ("d05_seed_leading_zero", ["--out", os.path.join(d, "o05"), "--seed", "007"], "DENY bad_int: seed"),
      ("d06_seed_unicode_digit", ["--out", os.path.join(d, "o06"), "--seed", "\u0661\u0662"], "DENY bad_int: seed"),
      ("d07_seed_cap_p1", ["--out", os.path.join(d, "o07"), "--seed", str(2 ** 32)], "DENY out_of_range: seed"),
      ("d08_chains_not_multiple", ["--out", os.path.join(d, "o08"), "--seed", SEED, "--chains", "301"], "DENY out_of_range: chains must be a multiple of 3"),
      ("d09_chains_cap_p1", ["--out", os.path.join(d, "o09"), "--seed", SEED, "--chains", "5001"], "DENY out_of_range: chains"),
      ("d10_prob_no_slash", ["--out", os.path.join(d, "o10"), "--seed", SEED, "--p-empty", "0.3"], "DENY bad_rational: p-empty"),
      ("d11_prob_gt_one", ["--out", os.path.join(d, "o11"), "--seed", SEED, "--p-drop", "3/2"], "DENY out_of_range: p-drop"),
      ("d12_prob_zero_den", ["--out", os.path.join(d, "o12"), "--seed", SEED, "--p-resolve", "1/0"], "DENY bad_rational: p-resolve"),
      ("d13_back_cap_p1", ["--out", os.path.join(d, "o13"), "--seed", SEED, "--back", "13"], "DENY out_of_range: back"),
      ("d14_repeated_option", ["--out", os.path.join(d, "o14"), "--seed", SEED, "--seed", "5"], "DENY bad_args: repeated option"),
      ("d15_out_is_script_folder", ["--out", H, "--seed", SEED], "DENY bad_out: --out must not be the script folder, inside it, or above it"),
      ("d16_out_exists_nonempty", ["--out", a, "--seed", SEED], "DENY bad_out: --out must be a new empty folder"),
      ("d17_out_symlink", ["--out", link, "--seed", SEED], "DENY bad_out: --out must be a new empty folder"),
      ("d18_missing_value", ["--out", os.path.join(d, "o18"), "--seed"], "DENY bad_args: missing value"),
    ]
    L.append("== DENY cases")
    for name, args, want in cases:
        rc, so, se = run(args)
        ok = rc == 2 and so == b"" and se.decode().rstrip("\n") == want and se.count(b"\n") == 1
        rec(name, ok, f"exit {rc} {se.decode().strip()} | want {want}")
    # boundary runs that must succeed
    L.append("== boundary runs")
    for name, args in (("b01_seed_cap", ["--seed", str(2 ** 32 - 1)]), ("b02_chains_min", ["--seed", SEED, "--chains", "3"]),
                       ("b03_chains_cap", ["--seed", SEED, "--chains", "4998"]), ("b04_back_zero", ["--seed", SEED, "--back", "0"]),
                       ("b05_back_cap", ["--seed", SEED, "--back", "12"]), ("b06_p_zero", ["--seed", SEED, "--p-empty", "0/1"])):
        rc, so, se = run(["--out", os.path.join(out, name)] + args)
        rec(name, rc == 0 and se == b"", f"exit {rc}")
    for name, args in (("b07_seed_cap_minus_1", ["--seed", str(2 ** 32 - 2)]), ("b08_chains_min_plus_3", ["--seed", SEED, "--chains", "6"]),
                       ("b09_chains_cap_minus_3", ["--seed", SEED, "--chains", "4995"]), ("b10_back_min_plus_1", ["--seed", SEED, "--back", "1"]),
                       ("b11_back_cap_minus_1", ["--seed", SEED, "--back", "11"])):
        rc, so, se = run(["--out", os.path.join(out, name)] + args)
        rec(name, rc == 0 and se == b"", f"exit {rc}")
    # v2 CLI probes (FIX4, F5, F10), run with cwd = the check --out folder so "--out -" stays inside scratch
    L.append("== v2 CLI probes")
    cd = os.path.join(out, "cli"); os.makedirs(cd)
    def crun(args):
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(H, "empty_handoff.py")] + args, capture_output=True, cwd=cd)
        return r.returncode, r.stdout, r.stderr
    deny_cli = [
      ("c01_int_11_digits", ["--out", "c01", "--seed", "12345678901"], "DENY bad_int: seed"),
      ("c02_int_leading_zeros", ["--out", "c02", "--seed", "00000000001"], "DENY bad_int: seed"),
      ("c03_rational_5_digit_parts", ["--out", "c03", "--seed", "1", "--p-empty", "10000/10000"], "DENY bad_rational: p-empty"),
      ("c04_rational_leading_zero", ["--out", "c04", "--seed", "1", "--p-empty", "03/10"], "DENY bad_rational: p-empty"),
    ]
    for name, args, want in deny_cli:
        rc, so, se = crun(args)
        rec(name, rc == 2 and so == b"" and se.decode().rstrip("\n") == want and se.count(b"\n") == 1, f"exit {rc} {se.decode().strip()} | want {want}")
    rc, so, se = crun(["--out", "c05", "--seed", "1234567890"])
    rec("c05_int_10_digits_in_range", rc == 0 and se == b"", f"exit {rc} {se.decode().strip()}")
    rc, so, se = crun(["--out", "c06", "--seed", "1", "--p-empty", "9999/9999"])
    rec("c06_rational_4_digit_parts", rc == 0 and se == b"", f"exit {rc}")
    rc, so, se = crun(["--out", "-", "--seed", "1"])
    rec("c07_out_dash_is_folder_name", rc == 0 and os.path.isfile(os.path.join(cd, "-", "results.out")), f"exit {rc} folder '-' created={os.path.isdir(os.path.join(cd, '-'))}")
    os.makedirs(os.path.join(cd, "existing_empty"))
    rc, so, se = crun(["--out", "existing_empty", "--seed", "1"])
    rec("c08_out_existing_empty_folder", rc == 0 and os.path.isfile(os.path.join(cd, "existing_empty", "results.out")), f"exit {rc}")
    rc, so, se = crun(["--out", "new/parent/leaf", "--seed", "1"])
    rec("c09_out_missing_parents_created", rc == 0 and os.path.isfile(os.path.join(cd, "new", "parent", "leaf", "results.out")), f"exit {rc}")
    rc, so, se = crun(["--out", "c10", "--seed", "1", "--p-resolve", "0/1"])
    rec("c10_zero_denominator_unmeasured", rc == 0 and so.count(b"false_open=0/0=unmeasured") == 4, f"exit {rc} count={so.count(b'false_open=0/0=unmeasured')}")
    os.symlink("nowhere", os.path.join(cd, "dangling"))
    rc, so, se = crun(["--out", "dangling/x", "--seed", "1"])
    rec("c11_os_error_dangling_parent", rc == 1 and so == b"" and b"Traceback" in se, f"exit {rc} (F5: filesystem error exits 1 with traceback, outside the DENY contract)")
    L.append(f"all checks ok: {ok_all}")
    open(os.path.join(out, "check.out"), "x").write("\n".join(L) + "\n"); print("\n".join(L))
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
