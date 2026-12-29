#!/usr/bin/env python3
"""w67-annals-daily-reissue-link: link Annals reissue events to Daily note labels.

Clean-room, Python stdlib only. Inputs are authored JSON tables of integers and
enum labels, not village pages.

Usage: python3 -I -B link_reissue.py EVENTS.json NOTES.json
"""
import json
import sys

REASONS = frozenset({
    "correction",
    "supplement",
    "clarification",
    "withdrawal",
    "replacement",
    "added_stories",
    "wrong_edition",
    "grade_chips",
    "unspecified",
    "not_reissued",
})
# Reasons that expect a visible revision note on the Daily issue.
EXPECT_NOTE = frozenset({
    "correction",
    "supplement",
    "clarification",
    "withdrawal",
    "replacement",
    "added_stories",
    "wrong_edition",
})
# Declared label families per reason.
FAMILY = {
    "correction": frozenset({"correction", "clarification", "supplement", "updated", "withdrawal"}),
    "supplement": frozenset({"supplement", "clarification", "correction", "updated"}),
    "clarification": frozenset({"clarification", "supplement", "correction", "updated"}),
    "withdrawal": frozenset({"withdrawal", "correction"}),
    "replacement": frozenset({"replacement", "reissued"}),
    "added_stories": frozenset({"reissued", "replacement"}),
    "wrong_edition": frozenset({"replacement", "reissued", "correction"}),
}
NOTE_CLASSES = frozenset({
    "correction",
    "clarification",
    "supplement",
    "updated",
    "editor_note",
    "replacement",
    "reissued",
    "withdrawal",
})
EVENT_KEYS = frozenset({"day", "issue", "reason"})
NOTE_KEYS = frozenset({"issue", "en", "ko"})
MAX_ROWS = 200
MAX_LABELS = 20


class Deny(Exception):
    """Raised for any malformed input."""


def is_int(value):
    # bool is a subclass of int in Python; JSON true/false must be rejected.
    return type(value) is int


def check_int(value, what):
    if not is_int(value):
        raise Deny("BAD_INT " + what)
    if value < 1 or value > 999:
        raise Deny("OUT_OF_RANGE " + what)


def validate_events(events):
    if not isinstance(events, list):
        raise Deny("BAD_TYPE events")
    if len(events) > MAX_ROWS:
        raise Deny("OUT_OF_RANGE events")
    for e in events:
        if not isinstance(e, dict):
            raise Deny("BAD_EVENT")
        if frozenset(e) != EVENT_KEYS:
            raise Deny("BAD_EVENT_KEYS")
        check_int(e["day"], "day")
        check_int(e["issue"], "issue")
        reason = e["reason"]
        if not isinstance(reason, str) or reason not in REASONS:
            raise Deny("BAD_ENUM reason")


def validate_notes(notes):
    if not isinstance(notes, list):
        raise Deny("BAD_TYPE notes")
    if len(notes) > MAX_ROWS:
        raise Deny("OUT_OF_RANGE notes")
    seen = set()
    for n in notes:
        if not isinstance(n, dict):
            raise Deny("BAD_NOTE")
        if frozenset(n) != NOTE_KEYS:
            raise Deny("BAD_NOTE_KEYS")
        check_int(n["issue"], "note issue")
        if n["issue"] in seen:
            raise Deny("DUPLICATE_NOTE_ISSUE")
        seen.add(n["issue"])
        for lang in ("en", "ko"):
            labs = n[lang]
            if not isinstance(labs, list):
                raise Deny("BAD_NOTE labels")
            if len(labs) > MAX_LABELS:
                raise Deny("OUT_OF_RANGE labels")
            for lab in labs:
                if not isinstance(lab, str) or lab not in NOTE_CLASSES:
                    raise Deny("BAD_ENUM label")


def classify_issue(events, notes_by_issue):
    rows = []
    for issue in sorted({e["issue"] for e in events}):
        evs = [e for e in events if e["issue"] == issue]
        reasons = sorted({e["reason"] for e in evs})
        # A missing note row for an issue means empty labels in both languages.
        notes = notes_by_issue.get(issue, {"en": [], "ko": []})
        en = set(notes["en"])
        ko = set(notes["ko"])
        rset = set(reasons)
        if rset == {"not_reissued"}:
            verdict = "NOT_REISSUED"
        elif reasons == ["unspecified"] or (rset <= {"unspecified", "grade_chips"} and "unspecified" in rset):
            verdict = "HOLD_REASON"
        elif rset == {"grade_chips"}:
            verdict = "HOLD_REASON"
        else:
            expecting = [r for r in reasons if r in EXPECT_NOTE]
            if not expecting:
                verdict = "HOLD_REASON"
            else:
                fam = set()
                for r in expecting:
                    fam |= FAMILY[r]
                en_ok = bool(en & fam)
                ko_ok = bool(ko & fam)
                if en_ok and ko_ok:
                    verdict = "LINKED"
                elif en_ok or ko_ok:
                    verdict = "ONE_LANGUAGE"
                elif ("editor_note" in en or "editor_note" in ko) and any(
                    r in {"correction", "withdrawal"} for r in expecting
                ):
                    # An editor's note alone does not count as a revision note.
                    verdict = "HOLD_LABEL"
                else:
                    verdict = "UNLINKED"
        rows.append({
            "issue": issue,
            "reasons": reasons,
            "en": sorted(en),
            "ko": sorted(ko),
            "verdict": verdict,
            "naive_correction_label": "correction" in en,
        })
    return rows


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise Deny("BAD_JSON " + type(exc).__name__)


def deny(msg):
    sys.stderr.write("DENY " + " ".join(str(msg).split()) + "\n")
    return 2


def main(argv):
    if len(argv) != 3:
        return deny("USAGE link_reissue.py EVENTS.json NOTES.json")
    try:
        events = load(argv[1])
        notes = load(argv[2])
        validate_events(events)
        validate_notes(notes)
    except Deny as exc:
        return deny(exc)
    notes_by = {n["issue"]: {"en": n["en"], "ko": n["ko"]} for n in notes}
    rows = classify_issue(events, notes_by)
    counts = {}
    naive_misses = 0
    out = []
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        # naive arm: reissued issue whose EN labels lack exactly "correction"
        if "not_reissued" not in r["reasons"] and not r["naive_correction_label"]:
            naive_misses += 1
        out.append(
            "issue={issue} reasons={reasons} en={en} ko={ko} verdict={verdict} naive_correction={naive}".format(
                issue=r["issue"],
                reasons=",".join(r["reasons"]),
                en=",".join(r["en"]) or "-",
                ko=",".join(r["ko"]) or "-",
                verdict=r["verdict"],
                naive="yes" if r["naive_correction_label"] else "no",
            )
        )
    out.append(
        "summary issues={n} linked={l} unlinked={u} hold={h} hold_label={hl} one_language={o} not_reissued={nr} naive_no_correction_label={nv}".format(
            n=len(rows),
            l=counts.get("LINKED", 0),
            u=counts.get("UNLINKED", 0),
            h=counts.get("HOLD_REASON", 0),
            hl=counts.get("HOLD_LABEL", 0),
            o=counts.get("ONE_LANGUAGE", 0),
            nr=counts.get("NOT_REISSUED", 0),
            nv=naive_misses,
        )
    )
    sys.stdout.write("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
