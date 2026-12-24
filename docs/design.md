# Design notes

## What a harness is, here

The model is not the product. What decides whether a group of agents is useful or dangerous is the system around
them: where the rules live, who can change them, who checks whose work, and where the machine has to stop and wait
for a person. This repo is that system, reduced to the parts that earned their place in real use.

## The rules directory

```text
rules/
  AGENTS.md      read this first: reading order, who writes what, the short list of "never"
  rules.md       the rules, one line each, with a stable ID and an origin
  checks.json    the machine-checkable form of some rules; every entry cites a rule ID
  flow.mmd       the flow as a diagram; stage nodes use a closed list of stage names
  CHANGELOG.md   newest first: what, why, who approved, who wrote, which files
  VERSION        vN · YYYY-MM-DD
  WRITER         the id of the single writer
  APPROVERS      the people who may approve gated changes and outbound batches
  NEEDS-HUMAN    path regexes that need a human signature
```

Conventions that turned out to matter:

- **IDs never change meaning.** A retired rule stays in the file, struck through, with a pointer to its
  replacement. Old reports that cite it still make sense.
- **Every rule says where it came from.** "Who decided this, and when?" is the first question in any dispute.
- **The version is visible on every artifact** (line 1 of each document, a comment in each diagram), so a screenshot
  or a pasted excerpt still says which version it was. The bump writes the stamps; `check.py` fails if one is off.
- **No backups inside the directory.** `rules.md.bak` is one more place to read a stale rule. Git is the backup.
- **Rules are guides, with a named exception.** Agents are told to challenge a rule that slows them down without
  protecting money, accounts, the law or the outbound channel, and to say so in their report. Rules that do protect
  those are not negotiable by an agent.

## What a bump does, in order

See [`diagrams/bump.mmd`](diagrams/bump.mmd).

1. Take the lock (one bump or rollback at a time per repository; wait up to `LOCK_WAIT` seconds).
2. Refuse if anything outside `rules/` is staged.
3. Read the writer and the approvers **from the last sealed version**, not from the working tree.
4. Verify the existing history. A bump never builds on a broken history.
5. Work out which files changed since the last tag, without rename detection.
6. If a changed path matches `NEEDS-HUMAN` (or is one of the gate files), require a listed approver.
7. Back up, then stamp: `VERSION`, line 1 of each stamped document, the comment in each diagram, a new changelog entry.
8. Run `check.py rules`. On failure, restore exactly the files that were stamped and exit; the author's edits stay.
9. Commit `rules vN: what (approved by X)` and tag `rules-vN`.
10. Verify the history again. If it does not add up, exit 3 and print how to undo.

### Things verification broke in the first version

These are worth listing because the first five were found by independent verification passes, not by the author
of the scripts:

- Two bumps at once produced a duplicated changelog entry and a tag whose commit did not match its changelog
  entry. Fix: the lock, unique temp files plus rename, and verification before and after.
- Renaming a gated file made the gate miss it (git reported the new path only). Fix: `--no-renames`.
- Emptying the gate list in the same bump opened the gate. Fix: the gate files are themselves always gated.
- A title containing `· v9 ·` confused changelog parsing and left a version marked as broken. Fix: reject it up front.
- The claim script wrote outside its folder when given `../` or a symlink. Fix: a strict name pattern, and a check
  on the resolved path.
- `mkdir` as a fallback lock let three processes in at once on one coreutils implementation. Fix: a pid file
  created with bash `noclobber`.

Each has a test in [`tests/test_versioning.sh`](../tests/test_versioning.sh).

## Checks: three layers, cheapest first

| Layer | Tool | Catches | Misses |
|---|---|---|---|
| Structure of the rules | `check.py rules` | dangling or duplicate IDs, copied rule text, stale stamps, stray backups, stages outside the closed list, checks citing dead rules | whether a rule is a good idea |
| Content of work products | `check.py scan`, `preflight.py` | known-bad patterns, missing required parts, wrong recipient, volume over the cap | anything phrased a new way |
| Independent verification | a fresh agent session, see the wave pattern | "passes with my own samples", wrong numbers, deliverables that were never finished | what it did not think to try (it lists that as NOT VERIFIED) |

Exit codes are the same everywhere: `0` clean, `1` findings, `2` the checker itself is out of date with the rules.
The third one matters: a checker that silently enforces last week's rules is worse than no checker.

A line a person has reviewed can carry the marker `check-ok` and is skipped. Use it sparingly; it is visible in diffs.

## The outbound gate

`outbox.py` keeps three facts apart that tend to blur:

- **what was checked** (preflight on these bytes),
- **what was approved** (a named person confirmed the first 8 hex digits of this SHA-256, under this rules version),
- **what is about to leave** (re-hashed and re-checked at the last moment).

`prepare` never overwrites an existing batch. `send` refuses a second run. A sender that fails stops the batch and
leaves the state as `partially_sent` for a person to resolve, because blind retries of an outward action are how
duplicates happen.

## Deliberately left out

- **Launching and scheduling agents.** Every vendor does it differently and it changes monthly. The contract here is
  a folder, a brief and a report.
- **Near-duplicate detection in preflight.** The private version had it (a similarity threshold across the batch).
  It is quadratic and domain-specific, so it is not in this generic version.
- **Parsing Mermaid for real.** The private version could call mermaid-cli; this one only checks stamps and stage names.
- **Secrets scanning.** Use a dedicated tool (for example gitleaks) in CI.
- **Cryptographic approvals.** An approval here is a recorded name. If you need proof, sign the manifest or the tag.
