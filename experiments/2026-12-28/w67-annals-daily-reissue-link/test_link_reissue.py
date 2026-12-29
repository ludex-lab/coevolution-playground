#!/usr/bin/env python3
"""Tests for w67-annals-daily-reissue-link. Stdlib only, no network."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "link_reissue.py")


def run_raw(events_text, notes_text):
    with tempfile.TemporaryDirectory() as d:
        ep = os.path.join(d, "e.json")
        np = os.path.join(d, "n.json")
        with open(ep, "w", encoding="utf-8") as f:
            f.write(events_text)
        with open(np, "w", encoding="utf-8") as f:
            f.write(notes_text)
        p = subprocess.run(
            [sys.executable, "-I", "-B", TOOL, ep, np],
            capture_output=True,
            text=True,
        )
        return p.returncode, p.stdout, p.stderr


def run(events, notes):
    return run_raw(json.dumps(events), json.dumps(notes))


def verdict(stdout, issue):
    for line in stdout.splitlines():
        if line.startswith("issue=%d " % issue):
            return line.split("verdict=")[1].split()[0]
    raise AssertionError("missing issue %d" % issue)


class LinkTests(unittest.TestCase):
    def assert_denied(self, code, out, err):
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("DENY "), err)
        self.assertEqual(len(err.splitlines()), 1, err)

    def test_observed_counts(self):
        with open(os.path.join(HERE, "observed_events.json"), encoding="utf-8") as f:
            events = json.load(f)
        with open(os.path.join(HERE, "observed_notes.json"), encoding="utf-8") as f:
            notes = json.load(f)
        code, out, err = run(events, notes)
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 72), "UNLINKED")
        self.assertEqual(verdict(out, 76), "HOLD_REASON")
        self.assertEqual(verdict(out, 61), "HOLD_LABEL")
        self.assertEqual(verdict(out, 62), "HOLD_LABEL")
        self.assertIn(
            "summary issues=27 linked=23 unlinked=1 hold=1 hold_label=2 "
            "one_language=0 not_reissued=0 naive_no_correction_label=9",
            out,
        )

    def test_planted_correction_reissue_without_note_is_unlinked(self):
        code, out, err = run(
            [{"day": 10, "issue": 5, "reason": "correction"}],
            [{"issue": 5, "en": [], "ko": []}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 5), "UNLINKED")
        # No note row at all for the issue also means empty labels.
        code, out, err = run([{"day": 10, "issue": 5, "reason": "correction"}], [])
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 5), "UNLINKED")

    def test_clarification_or_supplement_in_both_languages_links_correction(self):
        code, out, err = run(
            [{"day": 10, "issue": 8, "reason": "correction"}],
            [{"issue": 8, "en": ["clarification"], "ko": ["supplement"]}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 8), "LINKED")
        code, out, err = run(
            [{"day": 10, "issue": 9, "reason": "correction"}],
            [{"issue": 9, "en": ["supplement"], "ko": ["clarification"]}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 9), "LINKED")

    def test_note_in_only_one_language_is_one_language(self):
        code, out, err = run(
            [{"day": 10, "issue": 5, "reason": "correction"}],
            [{"issue": 5, "en": ["correction"], "ko": []}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 5), "ONE_LANGUAGE")
        code, out, err = run(
            [{"day": 10, "issue": 6, "reason": "correction"}],
            [{"issue": 6, "en": [], "ko": ["correction"]}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 6), "ONE_LANGUAGE")

    def test_editor_note_alone_is_hold_label(self):
        code, out, err = run(
            [{"day": 10, "issue": 7, "reason": "correction"}],
            [{"issue": 7, "en": ["editor_note"], "ko": ["editor_note"]}],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(verdict(out, 7), "HOLD_LABEL")

    def test_malformed_input_denied(self):
        cases = [
            ("not json", "[]"),
            ("[]", "{"),
            ("{}", "[]"),
            ("[]", "{}"),
            ('[{"day": 1, "issue": 2, "reason": "mystery"}]', "[]"),
            ('[{"day": 1, "issue": 2, "reason": "correction", "extra": 1}]', "[]"),
            ('[{"day": 1, "issue": 2}]', "[]"),
            ('[{"issue": 2, "reason": "correction"}]', "[]"),
            ('[{"day": 0, "issue": 2, "reason": "correction"}]', "[]"),
            ('[{"day": 1, "issue": 1000, "reason": "correction"}]', "[]"),
            ('[{"day": 1, "issue": 2, "reason": "correction"}]', '[{"issue": 2, "en": ["nope"], "ko": []}]'),
            ('[{"day": 1, "issue": 2, "reason": "correction"}]', '[{"issue": 2, "en": "correction", "ko": []}]'),
            (json.dumps([{"day": 1, "issue": 2, "reason": "correction"}] * 201), "[]"),
            ('[{"day": 1, "issue": 2, "reason": "correction"}]', json.dumps([{"issue": i + 1, "en": [], "ko": []} for i in range(201)])),
            ('[{"day": 1, "issue": 2, "reason": "correction"}]', json.dumps([{"issue": 2, "en": ["correction"] * 21, "ko": []}])),
        ]
        for events_text, notes_text in cases:
            with self.subTest(events=events_text[:60], notes=notes_text[:60]):
                self.assert_denied(*run_raw(events_text, notes_text))

    def test_usage_denied(self):
        p = subprocess.run([sys.executable, "-I", "-B", TOOL], capture_output=True, text=True)
        self.assert_denied(p.returncode, p.stdout, p.stderr)

    def test_bool_issue_denied(self):
        self.assert_denied(*run_raw('[{"day": 1, "issue": true, "reason": "correction"}]', "[]"))
        self.assert_denied(*run_raw('[{"day": true, "issue": 2, "reason": "correction"}]', "[]"))
        self.assert_denied(*run_raw(
            '[{"day": 1, "issue": 2, "reason": "correction"}]',
            '[{"issue": true, "en": [], "ko": []}]',
        ))
        self.assert_denied(*run_raw('[{"day": 1, "issue": false, "reason": "correction"}]', "[]"))

    def test_duplicate_notes_issue_denied(self):
        self.assert_denied(*run_raw(
            '[{"day": 1, "issue": 2, "reason": "correction"}]',
            '[{"issue": 2, "en": ["correction"], "ko": ["correction"]}, {"issue": 2, "en": [], "ko": []}]',
        ))

    def test_missing_en_denied(self):
        self.assert_denied(*run_raw(
            '[{"day": 1, "issue": 2, "reason": "correction"}]',
            '[{"issue": 2, "ko": []}]',
        ))

    def test_missing_ko_denied(self):
        self.assert_denied(*run_raw(
            '[{"day": 1, "issue": 2, "reason": "correction"}]',
            '[{"issue": 2, "en": []}]',
        ))

    def test_missing_event_keys_denied(self):
        self.assert_denied(*run_raw('[{"day": 1, "reason": "correction"}]', "[]"))


if __name__ == "__main__":
    unittest.main()
