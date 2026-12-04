"""Tests for the Four-Field Kono engine, gate and mutant runner. Stdlib only, no network."""

import io
import json
import os
import subprocess
import sys
import unittest

import kono as K
import mutants as M

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
VALID = os.path.join(FIX, "valid")


def board(rows):
    return [list(r) for r in rows]


def mv(text):
    return K.parse_move(text, "test")


def names(moves):
    return [K.move_text(m) for m in moves]


def game(setup, black="prefer_capture", white="prefer_block", max_plies=40, **extra):
    g = {"setup": setup, "players": {"black": black, "white": white}, "max_plies": max_plies,
         "timeout": {"seconds": 300, "on_expiry": "HOLD"}}
    g.update(extra)
    return K.parse_game(g)


DEFAULT = {"kind": "declared_default", "rows": ["bbbb", "bbbb", "wwww", "wwww"]}


def listed(rows, to_move="black"):
    return {"kind": "listed", "rows": rows, "to_move": to_move}


def call(argv):
    out, err = io.BytesIO(), io.BytesIO()
    rc = K.main(argv, out, err)
    return rc, out.getvalue(), err.getvalue()


class Rules(unittest.TestCase):
    def test_black_moves_first_on_declared_default(self):
        b, side = K.parse_setup(dict(DEFAULT))
        self.assertEqual(side, K.BLACK)
        self.assertEqual(K.play(game(DEFAULT, max_plies=1))["rows"][0][1], "black")

    def test_opening_must_capture(self):
        b, side = K.parse_setup(dict(DEFAULT))
        legal = K.legal_moves(b, side)
        self.assertEqual(names(legal), ["jump a1xa3", "jump b1xb3", "jump c1xc3", "jump d1xd3"])
        self.assertEqual(K.summarize(legal), "4 (0 step, 4 jump)")
        for text in ("step a2-a3", "step d2-d3"):
            self.assertEqual(K.check_move(b, side, mv(text)), "destination_occupied")

    def test_draughts_jump_over_opponent_is_illegal(self):
        b = board(["b...", "w...", "....", "...w"])
        self.assertEqual(K.check_move(b, K.BLACK, mv("jump a1xa3")), "jump_over_opponent")
        self.assertNotIn("jump a1xa3", names(K.legal_moves(b, K.BLACK)))

    def test_landing_must_hold_opponent(self):
        b = board(["b...", "b...", "....", "...w"])
        self.assertEqual(K.check_move(b, K.BLACK, mv("jump a1xa3")), "landing_not_opponent")
        b2 = board(["b...", "b...", "b...", "...w"])
        self.assertEqual(K.check_move(b2, K.BLACK, mv("jump a1xa3")), "landing_not_opponent")
        self.assertEqual(K.legal_moves(b2, K.BLACK)[0][0], "step")
        self.assertFalse([m for m in K.legal_moves(b, K.BLACK) if m[0] == "jump"])

    def test_jump_over_empty_and_lines(self):
        b = board(["b...", "....", "w...", "...w"])
        self.assertEqual(K.check_move(b, K.BLACK, mv("jump a1xa3")), "jump_over_empty")
        self.assertEqual(K.check_move(b, K.BLACK, mv("step a1-c1")), "not_on_a_line")

    def test_captures_are_optional(self):
        b = board(["bb..", "b...", "w...", "...w"])
        legal = names(K.legal_moves(b, K.BLACK))
        self.assertIn("jump a1xa3", legal)
        self.assertIn("step b1-c1", legal)
        self.assertIn("step b1-b2", legal)

    def test_no_diagonal_lines(self):
        b = board(["b...", "....", "....", "...w"])
        self.assertEqual(names(K.legal_moves(b, K.BLACK)), ["step a1-b1", "step a1-a2"])
        self.assertEqual(K.check_move(b, K.BLACK, mv("step a1-b2")), "not_on_a_line")
        b2 = board(["b...", ".b..", "..w.", "...w"])
        self.assertEqual(K.check_move(b2, K.BLACK, mv("jump a1xc3")), "not_on_a_line")
        self.assertNotIn("jump a1xc3", names(K.legal_moves(b2, K.BLACK)))

    def test_not_own_piece_and_empty_point(self):
        b = board(["b...", "....", "....", "...w"])
        self.assertEqual(K.check_move(b, K.BLACK, mv("step d4-d3")), "not_own_piece")
        with self.assertRaises(K.Deny) as ctx:
            K.check_move(b, K.BLACK, mv("step b1-b2"))
        self.assertEqual(ctx.exception.code, "empty_point")

    def test_apply_capture_removes_landing_piece(self):
        b = board(["b...", "b...", "w...", "...w"])
        after, captured = K.apply_move(b, K.BLACK, mv("jump a1xa3"))
        self.assertEqual(captured, (2, 0))
        self.assertEqual(["".join(r) for r in after], ["....", "b...", "b...", "...w"])
        self.assertEqual(K.count(after, K.WHITE), 1)


class Policies(unittest.TestCase):
    def test_prefer_capture_takes_first_jump(self):
        b = board(["bb..", "b...", "w...", "...w"])
        self.assertEqual(K.move_text(K.choose("prefer_capture", b, K.BLACK, K.legal_moves(b, K.BLACK))),
                         "jump a1xa3")

    def test_prefer_block_minimises_replies(self):
        b = board(["....", "....", "..b.", "..bw"])
        self.assertEqual(K.move_text(K.choose("prefer_block", b, K.BLACK, K.legal_moves(b, K.BLACK))),
                         "step c3-d3")

    def test_first_legal(self):
        b = board(["bb..", "b...", "w...", "...w"])
        self.assertEqual(K.choose("first_legal", b, K.BLACK, K.legal_moves(b, K.BLACK)),
                         K.legal_moves(b, K.BLACK)[0])


class Game(unittest.TestCase):
    def test_win_by_block(self):
        out = K.play(game(listed(["....", "....", "..b.", "..bw"]), black="prefer_block"))
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("BLACK_WINS", "blocked", 1))
        self.assertEqual(out["rows"][-1][5], "blocked")

    def test_blocked_side_to_move_loses(self):
        out = K.play(game(listed(["....", "....", "...b", "..bw"], to_move="white")))
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("BLACK_WINS", "blocked", 0))

    def test_win_by_capture(self):
        out = K.play(game(listed(["b...", "b...", "w...", "...."])))
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("BLACK_WINS", "captured_all", 1))
        self.assertEqual(out["rows"][-1][5], "capture,no_pieces")

    def test_cap_is_hold_never_a_win(self):
        out = K.play(game(DEFAULT, black="first_legal", white="first_legal", max_plies=12))
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("HOLD", "cap_reached", 12))
        self.assertNotIn(out["result"], K.WINS.values())
        text = K.render_game(game(DEFAULT, black="first_legal", white="first_legal", max_plies=12), out)
        self.assertIn("result: HOLD (cap_reached) after 12 plies; no winner", text)

    def test_expiry_holds_without_a_move(self):
        g = game(DEFAULT, stall_at_ply=3)
        out = K.play(g)
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("HOLD", "expired", 2))
        self.assertEqual(len(out["rows"]), 2)
        rc, stdout, _ = call(["play", os.path.join(FIX, "hold", "expired.json")])
        self.assertEqual(rc, 0)
        self.assertTrue(stdout.decode("utf-8").endswith("result: HOLD (expired) after 2 plies; no winner\n"))

    def test_expiry_under_deny_refuses(self):
        g = game(DEFAULT, stall_at_ply=2)
        g["timeout"] = {"seconds": 300, "on_expiry": "DENY"}
        with self.assertRaises(K.Deny) as ctx:
            K.play(g)
        self.assertEqual(ctx.exception.code, "expired")

    def test_explicit_illegal_move_is_rejected_not_played(self):
        out = K.play(game(listed(["b...", "w...", "....", "...w"]), moves=["jump a1xa3"]))
        self.assertEqual((out["result"], out["reason"], out["plies"], out["rows"]),
                         ("REJECTED", "jump_over_opponent", 0, []))

    def test_demo_game(self):
        g = K.parse_game(K.read_json(os.path.join(VALID, "game.json")))
        out = K.play(g)
        self.assertEqual(out["rows"][0][:3], (1, "black", "jump a1xa3"))
        self.assertEqual((out["result"], out["reason"], out["plies"]), ("BLACK_WINS", "captured_all", 21))
        for row in out["rows"]:
            self.assertEqual(row[1], "black" if row[0] % 2 else "white")


class Gate(unittest.TestCase):
    def test_sessions_match_declared(self):
        rc, stdout, stderr = call(["gate", os.path.join(VALID, "sessions.json"), os.path.join(VALID, "declared.json")])
        self.assertEqual((rc, stderr), (0, b""))
        self.assertTrue(stdout.decode("utf-8").endswith("declared table: match\n"))

    def test_planted_rows(self):
        sessions = K.parse_sessions(K.read_json(os.path.join(VALID, "sessions.json")))
        got = K.observe(sessions)
        self.assertEqual([r[0] for r in got], ["opening_must_capture", "draughts_jump_is_illegal",
                                               "jump_needs_opponent_on_landing", "win_by_block",
                                               "win_by_capture", "cap_is_hold"])
        self.assertEqual(got[0][1:], ("4 (0 step, 4 jump)", "REJECTED", "destination_occupied", 0))
        self.assertEqual(got[1][2:4], ("REJECTED", "jump_over_opponent"))
        self.assertEqual(got[2][2:4], ("REJECTED", "landing_not_opponent"))
        self.assertEqual(got[3][2:], ("BLACK_WINS", "blocked", 1))
        self.assertEqual(got[4][2:], ("BLACK_WINS", "captured_all", 1))
        self.assertEqual(got[5][2:], ("HOLD", "cap_reached", 12))

    def test_mismatch_fixtures_exit_one(self):
        names_seen = sorted(os.listdir(os.path.join(FIX, "mismatch")))
        self.assertEqual(len(names_seen), 8)
        for name in names_seen:
            rc, stdout, stderr = call(["gate", os.path.join(VALID, "sessions.json"),
                                       os.path.join(FIX, "mismatch", name)])
            self.assertEqual((name, rc, stderr), (name, 1, b""))
            self.assertIn(b"declared table: MISMATCH", stdout)

    def test_order_matters(self):
        rows = [("a", "s", "HOLD", "r", 1), ("b", "s", "HOLD", "r", 1)]
        self.assertTrue(K.compare(rows, rows[::-1]))
        self.assertEqual(K.compare(rows, list(rows)), [])

    def test_demo_matches_transcript(self):
        import demo
        data, errors, rc = demo.run()
        with open(os.path.join(HERE, "transcript.md"), "rb") as fh:
            self.assertEqual(data, fh.read())
        self.assertEqual((errors, rc), (b"", 0))
        self.assertIn(K.READING.encode("utf-8"), data)

    def test_cli_subprocess(self):
        proc = subprocess.run([sys.executable, "-B", os.path.join(HERE, "kono.py"), "play",
                               os.path.join(FIX, "bad", "unknown_policy.json")],
                              capture_output=True, cwd=HERE, timeout=60)
        self.assertEqual((proc.returncode, proc.stdout), (2, b""))
        self.assertEqual(len(proc.stderr.splitlines()), 1)


class Strict(unittest.TestCase):
    def test_bad_fixtures_deny(self):
        with open(os.path.join(FIX, "bad", "EXPECTED.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        files = sorted(f[:-5] for f in os.listdir(os.path.join(FIX, "bad")) if f != "EXPECTED.json")
        self.assertEqual(files, sorted(expected))
        self.assertGreaterEqual(len(files), 20)
        for name in files:
            rc, stdout, stderr = call(["play", os.path.join(FIX, "bad", name + ".json")])
            lines = stderr.decode("utf-8").splitlines()
            self.assertEqual((name, rc, stdout, len(lines)), (name, 2, b"", 1))
            self.assertTrue(lines[0].startswith("DENY %s: " % expected[name]), (name, lines[0]))

    def test_timeout_values(self):
        self.assertEqual(K.check_timeout({"seconds": 300, "on_expiry": "HOLD"}, "t", K.GAME_ON_EXPIRY)["on_expiry"], "HOLD")
        self.assertEqual(K.check_timeout({"seconds": 300, "on_expiry": "DENY"}, "t", K.GAME_ON_EXPIRY)["on_expiry"], "DENY")
        self.assertEqual(K.check_timeout(M.TIMEOUT, "TIMEOUT", K.RUNNER_ON_EXPIRY), {"seconds": 300, "on_expiry": "DENY"})
        for bad in ({"seconds": 300, "on_expiry": "HOLD"}, {"seconds": 300, "on_expiry": "PLAY"}):
            with self.assertRaises(K.Deny):
                K.check_timeout(bad, "t", K.RUNNER_ON_EXPIRY)
        for bad in ({"seconds": True, "on_expiry": "HOLD"}, {"seconds": 300.0, "on_expiry": "HOLD"},
                    {"seconds": 300}, {"seconds": 300, "on_expiry": 1}):
            with self.assertRaises(K.Deny):
                K.check_timeout(bad, "t", K.GAME_ON_EXPIRY)

    def test_type_checked_before_lookup(self):
        for setup in (None, [], "declared_default", {"kind": 3, "rows": []}):
            with self.assertRaises(K.Deny):
                K.parse_setup(setup)
        for text in (None, 5, ["step a1-a2"], "STEP a1-a2", "step a1-a2 ", "step ａ1-a2"):
            with self.assertRaises(K.Deny):
                K.parse_move(text, "t")

    def test_declared_shape(self):
        for obj in ({"rows": [["a", "b", "HOLD", "r", "1"]]}, {"rows": [["a", "b", "WIN", "r", 1]]},
                    {"rows": [["a", "b", "HOLD", "r"]]}, {"rows": {}}, {"rows": [], "seed": 1}):
            with self.assertRaises(K.Deny):
                K.parse_declared(obj)

    def test_sessions_shape(self):
        g = json.loads(json.dumps({"setup": DEFAULT, "players": {"black": "first_legal", "white": "first_legal"},
                                   "max_plies": 2, "timeout": {"seconds": 300, "on_expiry": "HOLD"}}))
        for obj in ({"sessions": []}, {"sessions": [{"id": "A", "game": g}]},
                    {"sessions": [{"id": "a", "game": g}, {"id": "a", "game": g}]}):
            with self.assertRaises(K.Deny):
                K.parse_sessions(obj)

    def test_usage(self):
        for argv in ([], ["run"], ["play"], ["gate", "x"]):
            rc, stdout, stderr = call(argv)
            self.assertEqual((rc, stdout), (2, b""))
            self.assertTrue(stderr.startswith(b"DENY usage: "))


class Runner(unittest.TestCase):
    def test_timeout_is_not_a_kill(self):
        self.assertEqual(M.classify(None, "", True, "m"), "TIMEOUT")
        self.assertFalse(M.is_killed("TIMEOUT"))

    def test_load_failure_is_crash(self):
        self.assertEqual(M.classify(M.LOAD_FAILED, "", False, "m"), "CRASH")
        self.assertFalse(M.is_killed("CRASH"))

    def test_probe_required(self):
        self.assertEqual(M.classify(0, '{"failures": 3, "errors": 0}\n', False, "m"), "CRASH")
        self.assertEqual(M.classify(0, 'PROBE_LOADED m\n{"failures": 3, "errors": 0}\n', False, "m"),
                         "KILLED-behaviour")

    def test_errors_only_is_crash(self):
        self.assertEqual(M.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 2}\n', False, "m"), "CRASH")
        self.assertEqual(M.classify(0, 'PROBE_LOADED m\n{"failures": 0, "errors": 0}\n', False, "m"), "SURVIVED")

    def test_required_list(self):
        self.assertEqual(M.REQUIRED, ("capture_over_opponent", "capture_onto_empty", "capture_mandatory",
                                      "white_moves_first", "diagonal_lines", "cap_counts_as_win",
                                      "blocked_side_wins", "timeout_plays_a_move"))
        self.assertEqual(M.TIMEOUT, {"seconds": 300, "on_expiry": "DENY"})


if __name__ == "__main__":
    unittest.main()
