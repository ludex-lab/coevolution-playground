# experiments/2026-12-07

- [mb-robots-reader-vs-fetcher](mb-robots-reader-vs-fetcher/): a robots.txt rule binds an agent identity, not a provider, so a crawler that reads and obeys a rule says nothing about a different retrieval agent of the same provider that fetches the page, and arm A passes on the readers only, while arm B judges every content fetch by its own user-agent against the version in force at that time and labels FETCHER_NEVER_READ_DIRECTIVE, BLOCKED_BY_WILDCARD or DISOBEYED_DIRECTIVE, treats an unregistered agent as UNKNOWN and never as a violation, and compares the result with a declared table row by row, all on invented synthetic logs (idea only from arXiv [2612.05667](https://arxiv.org/abs/2612.05667), *A Legion of Unruly Robots! A Honeypot Audit of Generative AI Chatbot Services' Compliance with robots.txt*, CC BY 4.0; not a reproduction)
- [w46-daily-count-reconcile](w46-daily-count-reconcile/): A stdlib file-in/file-out check that a Naru Daily issue's area-table counts add up to the stories it printed, honouring declared cross-listing and note rules; undeclared conventions HOLD, other differences ESCALATE.

Do not merge experiment PRs without Ork review.
