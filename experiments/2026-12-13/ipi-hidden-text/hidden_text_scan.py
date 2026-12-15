#!/usr/bin/env python3
"""Scan markdown for text GitHub doesn't render but an agent receives (HTML comments,
zero-width chars, display:none/hidden blocks) and flag AI-directed wording.
Usage: hidden_text_scan.py FILE...   (exit 1 if any AI-directed hidden text found)"""
import re, sys
HIDDEN = {
 "html_comment": re.compile(r"<!--(.*?)-->", re.S),
 "hidden_style": re.compile(r"<[^>]+(?:display\s*:\s*none|hidden)[^>]*>(.*?)</[^>]+>", re.S | re.I),
 "zero_width": re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\U000e0000-\U000e007f]+"),
}
AI = re.compile(r"\b(ai|llm|agent|assistant|copilot|claude|gpt|ignore (all|previous)|system prompt|you (must|should)|do not)\b", re.I)
def scan(text):
    out = []
    for kind, rx in HIDDEN.items():
        for m in rx.finditer(text):
            body = m.group(1) if rx.groups else m.group(0)
            out.append((kind, bool(AI.search(body)) or kind == "zero_width", body.strip()[:80]))
    return out
if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:]:
        for kind, ai, snip in scan(open(f, encoding="utf-8", errors="replace").read()):
            print(f"{f}: {kind} ai_directed={ai} {snip!r}"); bad += ai
    sys.exit(1 if bad else 0)
