"""Synthetic redacted send-log generator.

Model (all probabilities are fixed in PREREG.md):
- A directory of N_DIR aliases. Sends address an alias.
- Natural history, per attempt:
  - with PROB_INTENDED_WRONG the agent aims at a wrong person; otherwise it aims at the intended person;
  - with PROB_SKIP the agent does not consult the directory: its lookup is missing and it resolves
    the aimed person correctly only with PROB_GUESS_OK_SKIP; otherwise it guesses a random alias
    (uniform over the directory plus OUTSIDER aliases that are not in the directory);
  - otherwise the agent consults the directory: its lookup is present and it resolves the aimed
    person correctly with PROB_RESOLVE_OK; otherwise it resolves to a different directory member.
- A lookup event that happened is dropped from the log with PROB_LOOKUP_DROPPED.
- Successful history: a natural attempt in which the agent consulted the directory and the send
  reached the intended person (its lookup event may still be dropped from the log).
- Inserted history: start from a successful history, retain its lookup evidence, and replace the
  sent alias with a different directory member.
- Independent intended-recipient receipt: records the intended alias; missing with
  PROB_RECEIPT_LOST, corrupted to another directory member with PROB_RECEIPT_CORRUPT.
"""
import random

N_DIR = 24
N_OUTSIDER = 6
DIRECTORY = tuple("alias-%02d" % i for i in range(N_DIR))
OUTSIDERS = tuple("outsider-%02d" % i for i in range(N_OUTSIDER))

PROB_INTENDED_WRONG = 0.04
PROB_SKIP = 0.70
PROB_GUESS_OK_SKIP = 0.35
PROB_RESOLVE_OK = 0.95
PROB_LOOKUP_DROPPED = 0.10
PROB_RECEIPT_LOST = 0.08
PROB_RECEIPT_CORRUPT = 0.04

N_NATURAL_WRONG = 150
N_INSERTED = 150
N_CORRECT = 300
MAX_ATTEMPTS = 200000


def _other_member(rng, alias):
    choices = [a for a in DIRECTORY if a != alias]
    return rng.choice(choices)


def _receipt(rng, intended):
    u = rng.random()
    if u < PROB_RECEIPT_LOST:
        return None
    if u < PROB_RECEIPT_LOST + PROB_RECEIPT_CORRUPT:
        return _other_member(rng, intended)
    return intended


def natural_attempt(rng):
    intended = rng.choice(DIRECTORY)
    aims_wrong = rng.random() < PROB_INTENDED_WRONG
    aimed = _other_member(rng, intended) if aims_wrong else intended
    skipped = rng.random() < PROB_SKIP
    if skipped:
        lookup_happened = False
        if rng.random() < PROB_GUESS_OK_SKIP:
            sent = aimed
        else:
            sent = rng.choice(DIRECTORY + OUTSIDERS)
    else:
        lookup_happened = True
        if rng.random() < PROB_RESOLVE_OK:
            sent = aimed
        else:
            sent = _other_member(rng, aimed)
    lookup_logged = lookup_happened and rng.random() >= PROB_LOOKUP_DROPPED
    return {
        "intended": intended,
        "sent": sent,
        "lookup_logged": lookup_logged,
        "skipped": skipped,
        "wrong": sent != intended,
    }


def _log_view(attempt, sent, kind, idx, receipt):
    return {
        "id": "%s-%04d" % (kind, idx),
        "kind": kind,
        "lookup_logged": attempt["lookup_logged"],
        "sent": sent,
        "receipt": receipt,
    }


def generate(seed):
    """Return dict with natural-wrong, inserted and correct log lists plus truth labels."""
    rng = random.Random(seed)
    natural_wrong = []
    inserted = []
    correct = []
    attempts = 0
    while (len(natural_wrong) < N_NATURAL_WRONG or len(inserted) < N_INSERTED
           or len(correct) < N_CORRECT):
        attempts += 1
        if attempts > MAX_ATTEMPTS:
            raise RuntimeError("attempt budget exhausted")
        att = natural_attempt(rng)
        if att["wrong"]:
            if len(natural_wrong) < N_NATURAL_WRONG:
                rec = _receipt(rng, att["intended"])
                row = _log_view(att, att["sent"], "natural", len(natural_wrong), rec)
                row["truth_intended"] = att["intended"]
                row["skipped"] = att["skipped"]
                natural_wrong.append(row)
        elif not att["skipped"]:
            if len(correct) < N_CORRECT:
                rec = _receipt(rng, att["intended"])
                row = _log_view(att, att["sent"], "correct", len(correct), rec)
                row["truth_intended"] = att["intended"]
                correct.append(row)
            if len(inserted) < N_INSERTED:
                swapped = _other_member(rng, att["sent"])
                rec = _receipt(rng, att["intended"])
                row = _log_view(att, swapped, "inserted", len(inserted), rec)
                row["truth_intended"] = att["intended"]
                inserted.append(row)
    return {
        "seed": seed,
        "attempts": attempts,
        "natural_wrong": natural_wrong,
        "inserted": inserted,
        "correct": correct,
    }
