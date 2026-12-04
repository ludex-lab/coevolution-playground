"""Deterministic demo: one scripted game (prefer_capture vs prefer_block) and the
planted-session table checked against declared.json. Stdout is committed as
transcript.md and must match it byte for byte."""

import io
import os
import sys

import kono

HERE = os.path.dirname(os.path.abspath(__file__))
VALID = os.path.join(HERE, "fixtures", "valid")


def run():
    out, err = io.BytesIO(), io.BytesIO()
    rc_game = kono.main(["play", os.path.join(VALID, "game.json")], out, err)
    out.write(b"\n")
    rc_gate = kono.main(["gate", os.path.join(VALID, "sessions.json"), os.path.join(VALID, "declared.json")],
                        out, err)
    return out.getvalue(), err.getvalue(), (rc_game or rc_gate)


if __name__ == "__main__":
    data, errors, rc = run()
    sys.stdout.buffer.write(data)
    sys.stderr.buffer.write(errors)
    sys.exit(rc)
