"""Four-Field Kono (Culin 1895, ch. LXXVII) under a declared reading.

Stdlib only, no network, no PRNG. File in, text out.

DECLARED READING (not taken from Fig. 106, which is not legible in the OCR):
a 4 x 4 grid of points joined orthogonally; black fills ranks 1-2, white
fills ranks 3-4, so the board starts full (8 + 8). Black moves first.
A step moves one point along a line to an empty point. A capture jumps over
one adjacent piece of the mover's own colour and lands on the point just
beyond it, which must hold an opponent piece; that piece is removed.
Captures are optional. A side with no legal move on its turn loses
("blocked"); taking the last opponent piece wins ("captured_all").
Hitting max_plies, or a player expiry with on_expiry HOLD, is HOLD: no
move is played and no winner is named.

Usage:
  python3 -B kono.py play GAME.json
  python3 -B kono.py gate SESSIONS.json DECLARED.json
Malformed input: DENY, exit 2, empty stdout, one stderr line.
"""

import json
import re
import sys

MAX_BYTES = 8192
SIZE = 4
BLACK, WHITE, EMPTY = "b", "w", "."
NAMES = {BLACK: "black", WHITE: "white"}
FIRST = BLACK
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DEFAULT_ROWS = ("bbbb", "bbbb", "wwww", "wwww")
POLICIES = ("first_legal", "prefer_capture", "prefer_block")
GAME_ON_EXPIRY = ("HOLD", "DENY")
RUNNER_ON_EXPIRY = ("DENY",)
MAX_PLIES = 200
FILES = "abcd"
HOLD, REJECTED = "HOLD", "REJECTED"
WINS = {BLACK: "BLACK_WINS", WHITE: "WHITE_WINS"}
MOVE_RE = re.compile(r"\A(step|jump) ([a-d])([1-4])([-x])([a-d])([1-4])\Z")
ID_RE = re.compile(r"\A[a-z][a-z0-9_]{0,47}\Z")
READING = ("DECLARED READING: 4x4 orthogonal points; black fills ranks 1-2, white ranks 3-4; "
           "the board starts full (8 + 8); black moves first. Fig. 106 is not legible in the OCR, "
           "so this setup is a reading, not a reconstruction of the figure.")
SOURCE = ("Source: Stewart Culin, Korean Games (1895), ch. LXXVII Four-Field Kono; Internet Archive "
          "item koreangameswith00culigoog, possible-copyright-status NOT_IN_COPYRIGHT.")


class Deny(Exception):
    """Malformed input or an expiry under on_expiry DENY."""

    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- strict input

def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("duplicate_key", "key %r appears twice" % key)
        out[key] = value
    return out


def _constant(name):
    raise Deny("non_finite", "JSON contains %s" % name)


def load_json_bytes(data, where):
    if type(data) is not bytes:
        raise Deny("bad_type", "%s must be bytes" % where)
    if len(data) > MAX_BYTES:
        raise Deny("oversized", "%s is over %d bytes" % (where, MAX_BYTES))
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bom", "%s starts with a byte order mark" % where)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_encoding", "%s is not UTF-8" % where)
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)
    except ValueError as exc:
        raise Deny("bad_json", "%s: %s" % (where, str(exc).splitlines()[0]))


def read_json(path):
    if type(path) is not str:
        raise Deny("bad_type", "path must be a str")
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    except OSError as exc:
        raise Deny("unreadable", "%s: %s" % (path, exc.strerror))
    return load_json_bytes(data, path)


def need_keys(obj, required, optional, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    if "seed" in obj:
        raise Deny("seed_requested", "%s requests a seed; play is deterministic" % where)
    for key in required:
        if key not in obj:
            raise Deny("missing_key", "%s lacks %r" % (where, key))
    extra = sorted(k for k in obj if k not in required and k not in optional)
    if extra:
        raise Deny("unknown_key", "%s has unknown key %r" % (where, extra[0]))


def need_int(value, lo, hi, where):
    if type(value) is not int:
        raise Deny("bad_type", "%s must be an int" % where)
    if not lo <= value <= hi:
        raise Deny("bad_range", "%s must be %d..%d" % (where, lo, hi))
    return value


def need_choice(value, choices, code, where):
    if type(value) is not str:
        raise Deny("bad_type", "%s must be a str" % where)
    if value not in choices:
        raise Deny(code, "%s must be one of %s" % (where, "/".join(choices)))
    return value


def check_timeout(obj, where, accepted):
    """Shared timeout check: the game takes HOLD or DENY, the mutant runner DENY only."""
    need_keys(obj, ("seconds", "on_expiry"), (), where)
    need_int(obj["seconds"], 1, 3600, where + ".seconds")
    on_expiry = need_choice(obj["on_expiry"], accepted, "bad_on_expiry", where + ".on_expiry")
    return {"seconds": obj["seconds"], "on_expiry": on_expiry}


# ---------------------------------------------------------------- board

def opponent(side):
    return WHITE if side == BLACK else BLACK


def point_name(point):
    return FILES[point[1]] + str(point[0] + 1)


def move_text(move):
    kind, a, b = move
    return "%s %s%s%s" % (kind, point_name(a), "-" if kind == "step" else "x", point_name(b))


def move_key(move):
    return (move[1], move[2])


def count(board, side):
    return sum(row.count(side) for row in board)


def parse_setup(obj):
    if type(obj) is not dict:
        raise Deny("bad_type", "setup must be an object")
    kind = need_choice(obj.get("kind"), ("declared_default", "listed"), "bad_setup", "setup.kind")
    if kind == "declared_default":
        need_keys(obj, ("kind", "rows"), (), "setup")
    else:
        need_keys(obj, ("kind", "rows", "to_move"), (), "setup")
    rows = obj["rows"]
    if type(rows) is not list or len(rows) != SIZE:
        raise Deny("board_not_4x4", "setup.rows must list %d rows" % SIZE)
    for i, row in enumerate(rows):
        if type(row) is not str or len(row) != SIZE:
            raise Deny("board_not_4x4", "setup.rows[%d] must be %d cells" % (i, SIZE))
        for ch in row:
            if ch not in (BLACK, WHITE, EMPTY):
                raise Deny("bad_cell", "setup.rows[%d] has cell %r" % (i, ch))
    board = [list(row) for row in rows]
    nb, nw = count(board, BLACK), count(board, WHITE)
    if kind == "declared_default":
        if (nb, nw) != (8, 8):
            raise Deny("default_not_8_8", "declared default needs 8 + 8 pieces, got %d + %d" % (nb, nw))
        if tuple(rows) != DEFAULT_ROWS:
            raise Deny("default_layout", "declared default is black on ranks 1-2, white on ranks 3-4")
        return board, FIRST
    if nb > 8 or nw > 8 or nb == 0 or nw == 0:
        raise Deny("bad_piece_count", "listed setup needs 1..8 pieces a side, got %d + %d" % (nb, nw))
    side = need_choice(obj["to_move"], ("black", "white"), "bad_side", "setup.to_move")
    return board, BLACK if side == "black" else WHITE


def parse_move(text, where):
    if type(text) is not str:
        raise Deny("bad_type", "%s must be a str" % where)
    m = MOVE_RE.match(text)
    if m is None:
        raise Deny("bad_move", "%s %r is not 'step a1-a2' or 'jump a1xa3' on a1..d4" % (where, text))
    kind, f0, r0, sep, f1, r1 = m.groups()
    if (kind == "step") != (sep == "-"):
        raise Deny("bad_move", "%s %r: step uses '-', jump uses 'x'" % (where, text))
    return (kind, (int(r0) - 1, FILES.index(f0)), (int(r1) - 1, FILES.index(f1)))


def check_move(board, side, move):
    """None when legal, else the rule the move breaks. An empty source point is DENY."""
    kind, (r0, c0), (r1, c1) = move
    other = opponent(side)
    piece = board[r0][c0]
    if piece == EMPTY:
        raise Deny("empty_point", "move %s names an empty point" % move_text(move))
    if piece != side:
        return "not_own_piece"
    dr, dc = r1 - r0, c1 - c0
    if kind == "step":
        if (dr, dc) not in DIRS:
            return "not_on_a_line"
        if board[r1][c1] != EMPTY:
            return "destination_occupied"
        return None
    if dr % 2 or dc % 2 or (dr // 2, dc // 2) not in DIRS:
        return "not_on_a_line"
    middle, landing = board[r0 + dr // 2][c0 + dc // 2], board[r1][c1]
    if middle == other:
        return "jump_over_opponent"
    if middle != side:
        return "jump_over_empty"
    if landing != other:
        return "landing_not_opponent"
    return None


def legal_moves(board, side):
    moves = []
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] != side:
                continue
            for dr, dc in DIRS:
                for kind, k in (("step", 1), ("jump", 2)):
                    r1, c1 = r + dr * k, c + dc * k
                    if 0 <= r1 < SIZE and 0 <= c1 < SIZE:
                        move = (kind, (r, c), (r1, c1))
                        if check_move(board, side, move) is None:
                            moves.append(move)
    moves.sort(key=move_key)
    return moves


def apply_move(board, side, move):
    kind, (r0, c0), (r1, c1) = move
    new = [row[:] for row in board]
    captured = (r1, c1) if kind == "jump" else None
    new[r1][c1] = side
    new[r0][c0] = EMPTY
    return new, captured


def summarize(moves):
    jumps = sum(1 for m in moves if m[0] == "jump")
    return "%d (%d step, %d jump)" % (len(moves), len(moves) - jumps, jumps)


def choose(policy, board, side, legal):
    if policy == "prefer_capture":
        for move in legal:
            if move[0] == "jump":
                return move
        return legal[0]
    if policy == "prefer_block":
        best, best_n = None, None
        for move in legal:
            after, _ = apply_move(board, side, move)
            n = len(legal_moves(after, opponent(side)))
            if best_n is None or n < best_n:
                best, best_n = move, n
        return best
    return legal[0]


# ---------------------------------------------------------------- game

def parse_game(obj, where="game"):
    need_keys(obj, ("setup", "players", "max_plies", "timeout"), ("moves", "stall_at_ply"), where)
    board, to_move = parse_setup(obj["setup"])
    need_keys(obj["players"], ("black", "white"), (), where + ".players")
    players = {
        BLACK: need_choice(obj["players"]["black"], POLICIES, "bad_policy", where + ".players.black"),
        WHITE: need_choice(obj["players"]["white"], POLICIES, "bad_policy", where + ".players.white"),
    }
    max_plies = need_int(obj["max_plies"], 1, MAX_PLIES, where + ".max_plies")
    moves_in = obj.get("moves", [])
    if type(moves_in) is not list or len(moves_in) > max_plies:
        raise Deny("bad_type", "%s.moves must be a list of at most max_plies moves" % where)
    moves = [parse_move(m, "%s.moves[%d]" % (where, i)) for i, m in enumerate(moves_in)]
    stall = obj.get("stall_at_ply")
    if stall is not None:
        need_int(stall, 1, MAX_PLIES, where + ".stall_at_ply")
    timeout = check_timeout(obj["timeout"], where + ".timeout", GAME_ON_EXPIRY)
    return {"board": board, "to_move": to_move, "players": players, "max_plies": max_plies,
            "moves": moves, "stall_at_ply": stall, "timeout": timeout}


def play(game):
    board, side = game["board"], game["to_move"]
    start = summarize(legal_moves(board, side))
    rows, ply, result, reason = [], 0, None, None
    while True:
        legal = legal_moves(board, side)
        if not legal:
            result, reason = WINS[opponent(side)], "blocked"
            break
        if ply >= game["max_plies"]:
            result, reason = HOLD, "cap_reached"
            break
        if game["stall_at_ply"] == ply + 1:
            if game["timeout"]["on_expiry"] == "DENY":
                raise Deny("expired", "%s did not move within %d seconds at ply %d" % (
                    NAMES[side], game["timeout"]["seconds"], ply + 1))
            result, reason = HOLD, "expired"
            break
        if ply < len(game["moves"]):
            move = game["moves"][ply]
            why = check_move(board, side, move)
            if why is not None:
                result, reason = REJECTED, why
                break
        else:
            move = choose(game["players"][side], board, side, legal)
        board, captured = apply_move(board, side, move)
        ply += 1
        nxt = opponent(side)
        n_next = len(legal_moves(board, nxt))
        events = ["capture"] if captured else []
        if count(board, nxt) == 0:
            events.append("no_pieces")
        elif n_next == 0:
            events.append("blocked")
        rows.append((ply, NAMES[side], move_text(move), point_name(captured) if captured else "-",
                     n_next, ",".join(events) or "-"))
        if count(board, nxt) == 0:
            result, reason = WINS[side], "captured_all"
            break
        side = nxt
    return {"start": start, "rows": rows, "result": result, "reason": reason, "plies": ply,
            "board": board, "to_move": side}


def board_lines(board):
    lines = ["    a b c d"]
    for r in range(SIZE - 1, -1, -1):
        lines.append("  %d %s" % (r + 1, " ".join(board[r])))
    return lines


def render_game(game, outcome):
    out = ["# Four-Field Kono (네밭고누): one scripted game", "", READING, "", SOURCE, "",
           "players: black %s, white %s; max_plies %d; timeout seconds=%d on_expiry=%s" % (
               game["players"][BLACK], game["players"][WHITE], game["max_plies"],
               game["timeout"]["seconds"], game["timeout"]["on_expiry"]),
           "start: %s to move; legal %s" % (NAMES[game["to_move"]], outcome["start"]), "", "```"]
    out += board_lines(game["board"]) + ["```", "",
                                         "| ply | side | move | captured | next legal | events |",
                                         "|---|---|---|---|---|---|"]
    for row in outcome["rows"]:
        out.append("| %d | %s | %s | %s | %d | %s |" % row)
    out += ["", "final board:", "", "```"] + board_lines(outcome["board"]) + ["```", ""]
    if outcome["result"] == HOLD:
        out.append("result: HOLD (%s) after %d plies; no winner" % (outcome["reason"], outcome["plies"]))
    else:
        out.append("result: %s (%s) after %d plies" % (outcome["result"], outcome["reason"], outcome["plies"]))
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- gate

def parse_sessions(obj):
    need_keys(obj, ("sessions",), (), "sessions")
    items = obj["sessions"]
    if type(items) is not list or not items:
        raise Deny("bad_type", "sessions.sessions must be a non-empty list")
    out, seen = [], set()
    for i, item in enumerate(items):
        where = "sessions[%d]" % i
        need_keys(item, ("id", "game"), (), where)
        sid = item["id"]
        if type(sid) is not str or ID_RE.match(sid) is None:
            raise Deny("bad_id", "%s.id must match [a-z][a-z0-9_]*" % where)
        if sid in seen:
            raise Deny("duplicate_id", "%s repeats id %r" % (where, sid))
        seen.add(sid)
        out.append((sid, parse_game(item["game"], where + ".game")))
    return out


def parse_declared(obj):
    need_keys(obj, ("rows",), (), "declared")
    rows = obj["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "declared.rows must be a list")
    out = []
    for i, row in enumerate(rows):
        where = "declared.rows[%d]" % i
        if type(row) is not list or len(row) != 5:
            raise Deny("bad_type", "%s must be [id, start, result, reason, plies]" % where)
        for j in range(4):
            if type(row[j]) is not str:
                raise Deny("bad_type", "%s[%d] must be a str" % (where, j))
        need_choice(row[2], ("BLACK_WINS", "WHITE_WINS", HOLD, REJECTED), "bad_result", where + "[2]")
        need_int(row[4], 0, MAX_PLIES, where + "[4]")
        out.append(tuple(row))
    return out


def observe(sessions):
    rows = []
    for sid, game in sessions:
        outcome = play(game)
        rows.append((sid, outcome["start"], outcome["result"], outcome["reason"], outcome["plies"]))
    return rows


def compare(observed, declared):
    """Row by row, in order; a swap with equal counts still differs."""
    problems = []
    for i in range(max(len(observed), len(declared))):
        got = observed[i] if i < len(observed) else None
        want = declared[i] if i < len(declared) else None
        if got != want:
            problems.append("row %d: observed %s, declared %s" % (i + 1, got, want))
    return problems


def render_table(observed, problems):
    out = ["## Planted sessions", "", "| session | start legal | result | reason | plies |",
           "|---|---|---|---|---|"]
    for row in observed:
        out.append("| %s | %s | %s | %s | %d |" % row)
    holds = sum(1 for r in observed if r[2] == HOLD)
    wins = sum(1 for r in observed if r[2] in WINS.values())
    rejected = sum(1 for r in observed if r[2] == REJECTED)
    out += ["", "rows %d; wins %d; HOLD %d (never a win); REJECTED %d" % (len(observed), wins, holds, rejected)]
    if problems:
        out.append("declared table: MISMATCH")
        out += problems
    else:
        out.append("declared table: match")
    return "\n".join(out) + "\n"


def gate(sessions_path, declared_path):
    sessions = parse_sessions(read_json(sessions_path))
    declared = parse_declared(read_json(declared_path))
    observed = observe(sessions)
    problems = compare(observed, declared)
    return render_table(observed, problems), (0 if not problems else 1)


# ---------------------------------------------------------------- cli

def run_cli(argv):
    if type(argv) is not list or not argv:
        raise Deny("usage", "use: play GAME.json | gate SESSIONS.json DECLARED.json")
    if argv[0] == "play" and len(argv) == 2:
        game = parse_game(read_json(argv[1]))
        return render_game(game, play(game)), 0
    if argv[0] == "gate" and len(argv) == 3:
        return gate(argv[1], argv[2])
    raise Deny("usage", "use: play GAME.json | gate SESSIONS.json DECLARED.json")


def main(argv, out=None, err=None):
    out = out if out is not None else sys.stdout.buffer
    err = err if err is not None else sys.stderr.buffer
    try:
        text, rc = run_cli(argv)
    except Deny as exc:
        detail = " ".join(str(exc.detail).split())
        err.write(("DENY %s: %s\n" % (exc.code, detail)).encode("utf-8"))
        return 2
    out.write(text.encode("utf-8"))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
