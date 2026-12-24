# agent-harness

**Governance for a team of AI agents: one versioned source of rules, a single writer, independent verification, checks before anything leaves, and a human gate on what cannot be undone.**

Small on purpose: bash, git and the Python standard library. No dependencies, no network code, no LLM calls. It works with any agent you can point at a folder and a brief.

[![tests](https://github.com/juanfranpaezz/agent-harness/actions/workflows/tests.yml/badge.svg)](https://github.com/juanfranpaezz/agent-harness/actions/workflows/tests.yml)

## The problem

One agent in one session is easy to supervise. Several agents working in parallel for days are not. These are the failures this repo is built against. Most of them showed up, in use or under test, in the project it was extracted from (see [Results from real use](#results-from-real-use)):

- **Rules drift.** The same rule lives in five files and three of them are stale. Two agents follow different versions and both are "right".
- **Nobody knows what changed, or who agreed to it.** A limit that protects money gets edited as casually as a typo.
- **Builders grade their own work.** "Tests pass" turns out to mean "passes with my own 30 samples".
- **Agents collide.** Two sessions write the same file, or bump the same version, at the same time.
- **Irreversible actions happen by momentum.** The draft was approved; what got sent was the draft plus one more edit.

The answer here is not a smarter agent. It is the system around the agents: where truth lives, who may change it, who checks whom, and where the machine must stop and wait for a person.

## Architecture

```mermaid
flowchart TB
  human["Human maintainer<br/>approves money, external text, volume"]
  subgraph truth["rules/ · one versioned source of truth"]
    rules["rules.md<br/>rules with stable IDs"]
    checks["checks.json<br/>machine-checkable form"]
    log["CHANGELOG.md<br/>newest first, who approved"]
  end
  writer["Single writer<br/>bump-version.sh"]
  builders["Builders in parallel<br/>one folder each"]
  verifier["Independent verifier<br/>fresh context"]
  consolidator["Consolidator<br/>one summary"]
  gate["preflight + outbox<br/>prepare, then stop"]
  out["Outside world"]

  human -->|signs gated changes| writer
  writer -->|seal: stamp, log, check, commit, tag| truth
  truth -->|read rules vN| builders
  truth -->|read rules vN| verifier
  builders -->|artifacts + claims| verifier
  verifier -->|verdict per builder| consolidator
  consolidator -->|decisions only a person can make| human
  consolidator -->|proposed rule changes| writer
  consolidator -->|approved work| gate
  checks -->|every failure cites a rule ID| gate
  human -->|approves the exact batch| gate
  gate -->|only then| out
```

| Piece | What it does | Where |
|---|---|---|
| **Rules as code** | One file of rules with stable IDs (`VOL-1`, `MSG-4`), a reading order, "if two files disagree, `rules.md` wins", retired rules kept struck through so old references resolve | [`example/rules/`](example/rules) |
| **Single writer** | Only the agent named in `rules/WRITER` can seal a version. Everyone else leaves proposals in their own folder | [`bin/bump-version.sh`](bin/bump-version.sh) |
| **Versioning by script** | A bump is one command: gate → stamp every artifact → changelog entry → consistency check → commit → tag → verify history. If any step fails there is no version and the author's edits are intact | [`bin/bump-version.sh`](bin/bump-version.sh), [`bin/verify-history.sh`](bin/verify-history.sh) |
| **Approval on gated paths** | Paths listed in `rules/NEEDS-HUMAN` (money, external text, volume) need `--approved-by` a name from `rules/APPROVERS`. The changelog and the commit record who approved | [`example/rules/NEEDS-HUMAN`](example/rules/NEEDS-HUMAN) |
| **Rollback without deleting history** | Going back to v2 creates v4 with v2's content. Tags and changelog only move forward | [`bin/rollback.sh`](bin/rollback.sh) |
| **Consistency check** | Rules that a machine can check are data, each citing the rule ID it enforces. The tools refuse to run if that data cites a rule that is missing or retired | [`bin/check.py`](bin/check.py), [`example/rules/checks.json`](example/rules/checks.json) |
| **Wave pattern** | Parallel builders → independent verifier with a fresh context → consolidator. Brief and report templates; the delivery protocol is checked mechanically | [`bin/wave.py`](bin/wave.py), [`templates/`](templates), [`docs/wave-pattern.md`](docs/wave-pattern.md) |
| **Preflight** | Every item of a batch is judged before anything leaves. Each failure names its rule and its fix | [`bin/preflight.py`](bin/preflight.py) |
| **Human in the loop** | The harness prepares a batch, freezes its SHA-256 and stops. A listed person approves that exact hash. Any later edit, or a new rules version, voids the approval | [`bin/outbox.py`](bin/outbox.py) |
| **Claims** | Advisory locks with expiry for shared things that have no single owner | [`bin/claim.sh`](bin/claim.sh) |

## Quickstart (5 minutes)

Needs Linux with `bash`, `git`, `python3` (tested on 3.14 only) and `flock` (util-linux). Nothing to install.

```bash
git clone https://github.com/juanfranpaezz/agent-harness
cd agent-harness
bash example/quickstart.sh     # 14 steps in a throwaway repo, a few seconds
bash tests/run.sh              # 64 versioning checks + 42 tool tests + the quickstart end to end
```

Can those tests fail? `python3 tests/mutations.py` switches off one control at a time (the single-writer check, the human gate, the lock, the hash comparison after approval and 13 more) in a throwaway copy and runs the whole suite on each: 17 of 17 are caught. The first run caught 16; the survivor exposed a test that accepted a crash as a pass, and that test is now stricter. These are 17 hand-picked mutations, not a coverage number.

The quickstart copies an invented example project (a fictional "Example Co" whose agents draft maintenance notices for a person to approve) into a temporary git repo and shows each control doing its job. Most steps are the harness saying no:

```text
== 5. A gated change (volume cap 20 → 200) stops until a person approves
$ bin/bump-version.sh Raise the batch cap to 200 backlog
ERROR: a human approves this (gated paths: rules/checks.json rules/rules.md). Once they say OK: --approved-by <name from rules/APPROVERS>
(stopped, exit 1: this is the harness working)
$ bin/bump-version.sh Raise the batch cap to 200 backlog --approved-by maintainer
rules OK: v3 · 2026-12-24, 0 warning(s)
OK rules v3, commit 11d6d5a, tag rules-v3 · history OK: v1 to v3, 3 tags, linear, no repeats

== 9. Preflight before anything leaves: every failure names its rule and its fix
  ✗ n-103  office@lakeside-repairs.example.com
      PLACEHOLDER [MSG-4] unfilled placeholder '{date}'  → Fill in or delete the unfilled placeholder.
      RULE [MNY-1] money promise written by an agent: 'discount'  → remove it and flag the case for a person
PREFLIGHT FAIL: 1 PASS, 4 FAIL
REFUSED: preflight did not pass; nothing was queued. Fix the drafts and prepare again.

== 11. The approval is bound to the exact bytes: edit after approval and the send is refused
$ python3 bin/outbox.py send outbox/notices-001
REFUSED: batch.json is not what was approved (content changed after approval)
```

(Output shortened. The example sender is a dry run that writes a log file; this repo contains no code that sends anything anywhere.)

### Use it in your own project

```bash
cp -r agent-harness/bin agent-harness/templates your-repo/
cp -r agent-harness/example/rules your-repo/rules      # then rewrite rules.md and checks.json for your case
cd your-repo
AGENT=lead bin/bump-version.sh "Rules are born" "one source of truth" --approved-by maintainer
bin/read-rules.sh builder-a                            # → "Read rules v1, commit abc1234"
python3 bin/wave.py new waves/first --builders a,b,c   # briefs pinned to v1; launch one fresh session per folder
python3 bin/wave.py status waves/first                 # who delivered, on which rules version, with what status
```

## The wave pattern

```mermaid
flowchart LR
  brief["Briefs<br/>pinned to rules vN"] --> a["builder a"]
  brief --> b["builder b"]
  brief --> c["builder c"]
  a --> art["Artifacts<br/>+ REPORT.md (claims)"]
  b --> art
  c --> art
  art --> v["Verifier<br/>fresh context<br/>re-runs from the artifact"]
  v --> ver["VERIFICATION.md<br/>APPLY / DO NOT APPLY / NO DELIVERY"]
  ver --> k["Consolidator<br/>re-runs what passed<br/>applies specified fixes"]
  k --> sum["SUMMARY.md<br/>decision first"]
  sum --> h["Human decides"]
  sum -.->|proposed rule changes| w["Single writer<br/>seals rules vN+1"]
  w -.-> brief
```

Three roles, three rules:

1. **Builders** work in parallel, one folder each, and never see each other's work. A builder's report is a list of claims, not a verdict.
2. **The verifier** starts with a fresh context. It does not read the builders' briefs or conversations. It re-runs each deliverable from the artifact, at real volume, and tries to break it. It must show that each of its own checks can fail.
3. **The consolidator** re-runs what passed in a clean clone, applies the small fixes the verifier specified, and writes one short summary for the one person who decides, with the decision first.

Every report starts with `Read rules vN, commit abc` and ends with `STATUS: DONE` or `STATUS: HARD_STOP <reason>`. `wave.py status` checks that mechanically, so a session that stopped silently or worked from stale rules is visible at a glance. Details and the launch loop: [`docs/wave-pattern.md`](docs/wave-pattern.md).

## The human gate

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> rejected: preflight fails (rule ID + fix)
  draft --> awaiting_approval: prepare · preflight passes · SHA-256 frozen
  awaiting_approval --> approved: a listed person confirms the hash
  awaiting_approval --> draft: content edited · prepare again
  approved --> draft: content or rules version changed
  approved --> sent: send · re-checks hash, rules version, preflight
  approved --> partially_sent: sender failed · stop, a person decides
  sent --> [*]
```

The approval is for bytes, not for intent. `send` re-checks four things at the last moment: there is an approval, the batch is byte-identical to what was approved, the rules are the version it was approved under, and preflight still passes. A batch is never sent twice and a failed sender stops the batch instead of retrying on its own.

## Design decisions, and why

| Decision | Why | What it costs |
|---|---|---|
| **One file owns each rule; everything else cites the ID** | Copies go stale silently. `check.py` fails a version where another file repeats a rule's text or cites an ID that does not exist | Readers follow a reference instead of reading inline |
| **A single writer, not merge-by-everyone** | With many agents, concurrent edits to the rules are the expensive failure. Proposals are cheap; a bent history is not | The writer is a bottleneck by design |
| **Trust is anchored at the last sealed version** | Writer, approvers and gate list are read from the previous tag, so editing those files in the working tree does not grant the permission in the same bump | First version needs a human, since everything is new |
| **Humans approve paths, not everything** | A person who must approve every change stops reading. Three kinds of change need a signature: money, text that leaves, volume. The rest the writer changes and logs | The gate looks at paths, not meaning: a typo fix in a gated file also needs a signature |
| **Bump = one command that can only fully succeed or leave no trace** | A half-stamped rules folder is worse than no version. Files are written to a temp file and renamed; a failed check restores exactly the stamped files | More code in the bump than a `git tag` |
| **History is verified before and after every bump** | Tags contiguous, each on its own commit, linear, changelog matching commit subjects. Refuses to build on a broken history | A few hundred milliseconds per bump |
| **Rollback creates a new version** | "Go back" must not erase what happened or who approved it | Version numbers grow |
| **Machine-checkable rules are data that cite rule IDs** | The checker cannot enforce a rule that was retired, or keep enforcing an old limit after the rule changed: it exits 2, "stale", instead of passing | Two files to keep aligned (the check enforces that they are) |
| **The verifier gets a fresh context and no brief** | A verifier that inherits the builder's story repeats the builder's blind spots | It costs a full extra session per wave |
| **Approval bound to a content hash and a rules version** | The dangerous edit is the one made after the approval | A one-character fix means approving again |
| **Lock with `flock`, fallback to a noclobber pid file, not `mkdir`** | `mkdir` as a lock is folklore; on one coreutils implementation we tested, three concurrent `mkdir` calls on the same path all reported success | Linux-first |
| **No dependencies, no agent SDK** | The harness should outlive the model and the vendor. The original project had to move its recurring work off one model vendor on a fixed date; plain scripts were the portable part | No orchestration: you launch the sessions |

More detail, including what was deliberately left out: [`docs/design.md`](docs/design.md).

## Results from real use

This repo is a generalised rewrite of a harness I built and ran in a private project in December 2026, where several agent sessions prepared outbound text and operational scripts for one human decision-maker. The private repo stays private; the numbers below come from its verification reports and are stated as they were measured there. They describe the original scripts and process, not this rewrite.

- **One wave: 11 builder sessions in parallel, 1 verifier, 1 consolidator.** The verifier returned **4 "do not apply"** verdicts out of 11:
  - A builder reported 30 of 30 passing. That was true for its own 30 samples. The verifier ran the same generator against 150 real records: **8 passed, 142 failed** the preflight.
  - **34 of 85** texts in another deliverable used a term banned by a plain-language rule that had been added that same night.
  - One outbound template was missing two required lines.
  - One session had not finished (its README still said "in progress"); it was recorded as "no delivery" instead of being read as done.
- The verifier also opened 23 factual claims at their source: 22 matched, 1 could not be checked and was reported as not verified.
- The consolidator re-ran everything in a clean clone before summarising: 10 of 10 test runs passed and the 4 "do not apply" verdicts still held.
- **The versioning scripts went through the same loop.** Before the fix, two bumps at the same time broke the history in 3 of 3 runs. After it, an independent verifier reported **23 pass, 2 fail, 7 warnings**. The 2 failures were new holes that the builder had not found: the human gate could be bypassed (by renaming a gated file, or by emptying the gate list in the same bump), and a title containing `· v9 ·` left a version marked as broken. Both are closed here and have tests in [`tests/test_versioning.sh`](tests/test_versioning.sh).
- 41 path-escape attempts against the claim script (`../`, absolute paths, symlinks, injected arguments): 0 writes outside its folder.
- **The consistency check on a real tree:** 206 files scanned against 27 line rules plus jargon and schedule checks produced 501 findings (247 errors, 254 warnings). Its own second version found three bugs in the first one, including a total that said 401 when the real count was 392.
- **The check also stopped its own author.** The first real bump was blocked by 5 backup copies (`.bak`) sitting in the rules folder.

What this evidence does not show: it is one project, a few days, one person. There is no measurement of long-term effect and no comparison against running without the harness.

## Limits

- **The gates stop mistakes, not malice.** `AGENT=lead` and `--approved-by maintainer` are words an agent can type. The harness makes the honest path the easy one and makes violations visible (the changelog, `verify-history.sh` and `read-rules.sh` all tell on a write that skipped the process). For hard enforcement, put the approving step behind something the agent does not hold: a protected branch, a CI environment with required reviewers, a signing key.
- **The human gate looks at paths, not meaning.** A typo in a gated file needs a signature; a dangerous sentence in an ungated file does not.
- **Checks are patterns.** A rule phrased another way slips through `check.py`. It complements the verifier; it does not replace it.
- **One machine, one disk.** The lock and the claims coordinate processes that see the same folder. Across machines the rule is still "one writer", and git rejects the second push.
- **Linux-first.** The scripts use GNU `sed`, `date`, `realpath` and `flock`. macOS is untested.
- **A bump killed halfway** (power loss, `kill -9`) can leave `rules/` half-stamped. Way out: `git reset -q && git checkout -- rules`, then bump again.
- **It does not launch or schedule agents,** measure output quality, or manage credentials. `wave.py` scaffolds folders and audits the delivery protocol; you start the sessions.
- **The example sender is a dry run.** `--sender-cmd` lets you plug in your own; what that command does is on you.

## How this differs from `harness`

My other public repo, [`harness`](https://github.com/juanfranpaezz/harness), works at the level of one coding session: a Claude Code plugin with an independent verifier agent and a verification doctrine. This repo is the layer above it and is agent-agnostic: how many agents share one set of rules, how those rules change, and where a person signs.

## Repository layout

```text
bin/            the harness: 5 bash scripts for versioning and claims, 4 python tools for checks, gate and waves
example/        an invented project to run it against, and quickstart.sh
templates/      briefs for builder, verifier, consolidator; report and verification templates
docs/           design notes, the wave pattern, Mermaid diagram sources
tests/          bash tests/run.sh runs everything; mutations.py checks that the tests can fail
```

## License

MIT. See [LICENSE](LICENSE).
