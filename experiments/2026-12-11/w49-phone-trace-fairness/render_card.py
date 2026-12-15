"""Render the pinned fair case as a plain-text phone for a human play test; stdout equals play_card.md.

Usage: python3 -B render_card.py [CASE.json]   (default fixtures/fair_case.json)

The card shows only the phone: the case title and every trace, grouped by app and in time order. It never shows
the slot names, the candidate lists, the solution, or the fact atoms; the host holds those (in the case file) and
reads the questions and their options out loud. Before printing, the renderer refuses (exit 1, nothing on stdout)
if any solution value or slot name appears in the title or in a trace's prose, so the card cannot give it away.
"""

import os
import sys

import fairness as F

HERE = os.path.dirname(os.path.abspath(__file__))
APPS = (("msg", "Messages"), ("photo", "Photos"), ("txn", "Transactions"))
HIDDEN_WORDS = ("eliminate", "require", "answer")


def leaks(case):
    """Every (place, hidden string) pair where the shown text would reveal a hidden value."""
    hidden = list(case["answer"].values()) + list(case["slots"]) + list(HIDDEN_WORDS)
    shown = [("title", case["title"])] + [(item["id"], item["text"]) for item in case["items"]]
    return [(where, word) for where, body in shown for word in hidden if word.lower() in body.lower()]


def render(case):
    sizes = ", ".join(str(len(c)) for c in case["slots"].values())
    lines = ["# " + case["title"], "",
             "SYNTHETIC: an invented case with invented people; no real person, place or game is shown.", "",
             "You are holding someone else's phone. Three apps are open. Read the traces and work out what",
             "happened tonight. No single trace tells you; you will need traces from all three apps.", ""]
    for channel, heading in APPS:
        lines.append("## " + heading)
        lines.append("")
        rows = sorted((item["time"], item["id"], item["text"]) for item in case["items"] if item["channel"] == channel)
        for clock, _, body in rows:
            lines.append("- %s  %s" % (clock, body))
        lines.append("")
    lines.append("## For the player")
    lines.append("")
    lines.append("The host reads out %d questions (with %s options) and takes your pick for each." % (
        len(case["slots"]), sizes))
    return "".join(line + "\n" for line in lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = argv[0] if argv else os.path.join(HERE, "fixtures", "fair_case.json")
    try:
        case = F.parse_case(F.parse_bytes(F.read(path, "case file"), "case"))
    except F.Deny as exc:
        sys.stderr.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    case = dict(case, answer=dict(zip(case["slots"], case["answer"])))
    found = leaks(case)
    if found:
        sys.stderr.write("HOLD card_reveals=%s:%s\n" % found[0])
        return 1
    sys.stdout.write(render(case))
    return 0


if __name__ == "__main__":
    sys.exit(main())
