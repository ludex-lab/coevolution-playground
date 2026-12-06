"""Run the lineage view on the real-bytes case and on the synthetic plants; stdout equals transcript.md."""

import os
import sys

import lineage

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    codes = []
    for title, case in (("real bytes (pinned copies from main)", "real"),
                        ("synthetic plants (invented slugs, dates and PR numbers)", "synthetic/plants")):
        text, code = lineage.run(os.path.join(HERE, "fixtures", *case.split("/")))
        sys.stdout.write("<<< %s >>>\n\n" % title)
        sys.stdout.write(text)
        sys.stdout.write("\n")
        codes.append(code)
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
