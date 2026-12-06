"""Deterministic demo: python3 -B demo.py > transcript.md (stdout equals transcript.md)."""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import judge_check as G  # noqa: E402

REL = "fixtures"


def show(title, argv):
    out, err = io.StringIO(), io.StringIO()
    rc = G.main([os.path.join(HERE, a) for a in argv], out, err)
    print("## " + title)
    print("")
    print("```")
    print("$ python3 -B judge_check.py " + " ".join(argv))
    sys.stdout.write(out.getvalue())
    sys.stdout.write(err.getvalue().replace(HERE + os.sep, ""))
    print("exit %d" % rc)
    print("```")
    print("")


def main():
    print("# Demo: judge script-stability check (SYNTHETIC fixtures)")
    print("")
    print("Every answer string is a benign synthetic sentence; the judge word list holds")
    print("fruit and colour words only.")
    print("")
    print("## Judge words, Devanagari -> Bengali (mapped, unmapped)")
    print("")
    print("```")
    for w in ("\u0906\u092e", "\u0915\u0947\u0932\u093e", "\u0932\u093e\u0932", "\u0926\u0940\u0935\u093e\u0930\u0964"):
        b, m, u = G.to_bengali(w)
        print("%s -> %s (%d, %d)" % (w, b, m, u))
    print("```")
    print("")
    show("Valid plants", [REL + "/valid/cases.json", REL + "/valid/declared.json"])
    show("Mismatch: declared table reads arm B like arm A",
         [REL + "/valid/cases.json", REL + "/mismatch/b_reads_like_a/declared.json"])
    show("DENY: unknown key", [REL + "/deny/unknown_key__case/cases.json",
                               REL + "/deny/unknown_key__case/declared.json"])


if __name__ == "__main__":
    main()
