v0 · unversioned

# AGENTS.md · read this first

1. Reading order: this file → `rules.md` (check the version on line 1) → `CHANGELOG.md` (first entry) → `flow.mmd` (your stage) → your brief.
2. Start every report with the line printed by `bin/read-rules.sh <your-id>` (GOV-5).
3. **If two files contradict each other, `rules.md` wins.** Tell the writer.
4. What the maintainer says in chat overrides everything; the writer then moves it into `rules.md` and logs it.

## Who writes what
5. This directory has a single writer, named in `WRITER` (GOV-1). One file, one owner.
6. Everyone else: put your proposed change in `proposals/<your-id>/` and say so in your report.
7. The maintainer approves only what `NEEDS-HUMAN` lists (GOV-2). The writer changes the rest and says so in one line.

## Never
8. Answer a customer (ACT-2) or send anything yourself (ACT-1): prepare, stop, hand over.
9. Promise anything about money (MNY-1).
10. Repeat a rule's text in another file (GOV-3).
11. End without a `STATUS:` line (GOV-4).
12. Approve your own work (GOV-6).

Rules are guides, except the ones that protect money, accounts, the law or the outbound channel. If a rule slows you
down without protecting any of those, say so in your report and propose a change.
