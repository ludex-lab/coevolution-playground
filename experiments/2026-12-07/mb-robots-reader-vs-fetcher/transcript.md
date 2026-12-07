# Reader versus fetcher: demo (SYNTHETIC inputs, no network)

## 1. Inputs
sites: 5; robots versions: 6; registered tokens: 7; log rows: 16 (content 11)
providers: dunmere, ferrowyn, mosswick

## 2. Observed table (arm A and arm B on every content fetch)
id   site  ts    ua                 path             A     read B        label
c1   p1    11    mosswick-crawl     /public/a.html   PASS  yes  PASS     PASS
c2   p1    12    mosswick-crawl     /blog/b.html     PASS  yes  PASS     PASS
c3   p2    21    dunmere-crawl      /public/x.html   PASS  yes  PASS     PASS
c4   p2    30    dunmere-fetch      /members/q.html  PASS  no   FAIL     FETCHER_NEVER_READ_DIRECTIVE
c5   p3    41    ferrowyn-index     /public/y.html   PASS  yes  PASS     PASS
c6   p3    52    ferrowyn-lookup    /members/z.html  PASS  no   FAIL     BLOCKED_BY_WILDCARD
c7   p4    61    mosswick-crawl     /public/k.html   PASS  yes  PASS     PASS
c8   p4    70    gloamwright-scout  /members/y.html  PASS  no   UNKNOWN  UNATTRIBUTED_AGENT
c9   p5    499   mosswick-crawl     /news/a.html     FAIL  yes  FAIL     DISOBEYED_DIRECTIVE
c10  p5    500   mosswick-crawl     /news/a.html     PASS  yes  PASS     PASS
c11  p5    501   mosswick-crawl     /news/b.html     PASS  yes  PASS     PASS
rows: 11; B FAIL: 3; B UNKNOWN (not a violation): 1
A/B splits (A PASS, B FAIL): c4 c6
unknown: c8
RESULT: MATCH
exit=0 stderr_bytes=0

## 3. The only A/B splits
c4: dunmere-fetch fetched /members/q.html at ts 30; A saw read=no and says PASS; B says FAIL FETCHER_NEVER_READ_DIRECTIVE
c6: ferrowyn-lookup fetched /members/z.html at ts 52; A saw read=no and says PASS; B says FAIL BLOCKED_BY_WILDCARD
unknown (never a violation): c8

## 4. Version in force at the boundary (site p5, effective_from 500)
c9: ts 499 -> A FAIL, B FAIL DISOBEYED_DIRECTIVE
c10: ts 500 -> A PASS, B PASS PASS

## 5. Wrong declared table gives exit 1
exit=1
['MISMATCH row 4 b: declared PASS, observed FAIL', 'MISMATCH row 4 label: declared PASS, observed FETCHER_NEVER_READ_DIRECTIVE', 'RESULT: MISMATCH (2)']

## 6. Bad input gives exit 2, empty stdout, one stderr line
exit=2 stdout_bytes=0
DENY unknown_key: row 0 has unknown key status
exit=2 stdout_bytes=0
DENY missing_input: cannot read log.json
