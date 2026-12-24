# The wave pattern

A wave is one round of parallel work with a built-in second opinion:
**builders in parallel → one independent verifier → one consolidator → one human decision.**
See [`diagrams/wave.mmd`](diagrams/wave.mmd).

## Why not just more builders

Parallel builders multiply output and multiply unverified claims at the same rate. In the wave this pattern comes
from, 4 of 11 deliverables should not have been applied as delivered. Three of those builders had reported their own
work as finished and tested. None of them was lying: one had tested with its own 30 samples, one had read the rules
before a change. A second pass by the same session would have found the same result again. The fourth had not
finished at all, and its folder could have been read as a delivery.

## Roles

| Role | Sees | Does not see | Writes | Template |
|---|---|---|---|---|
| Builder | rules, its own brief, its inputs | other builders | its folder + `REPORT.md` | [`BRIEF-builder.md`](../templates/BRIEF-builder.md), [`REPORT.md`](../templates/REPORT.md) |
| Verifier | rules, every delivered folder | the briefs, the builders' conversations | `VERIFICATION.md` + scripts and raw logs | [`BRIEF-verifier.md`](../templates/BRIEF-verifier.md), [`VERIFICATION.md`](../templates/VERIFICATION.md) |
| Consolidator | rules, the verification, the delivered folders | — | `SUMMARY.md` + fixed copies in its own folder | [`BRIEF-consolidator.md`](../templates/BRIEF-consolidator.md) |
| Human | the summary | — | decisions | — |

Nobody writes in `rules/` during a wave. Proposed rule changes travel in reports; the single writer seals them
afterwards, which is also what makes the next wave start from a new version.

## What makes the verifier independent

- **Fresh context.** A new session, not a continuation of a builder's.
- **No expected answer in its brief.** It is told what to judge, not what the result should be.
- **From the artifact.** It runs the delivered command from a clean copy and re-derives every number.
- **At real volume.** The builder's samples are the builder's story.
- **Its checks can fail.** For each check, it shows an input that turns it red.
- **Honest scope.** What it could not check is listed as NOT VERIFIED, never implied.

## The delivery protocol

Two lines make a wave auditable without reading anything else:

```text
Read rules v7, commit 3f2a9c1        ← first line: which rules this work was done under
...
STATUS: DONE                         ← last line: or STATUS: HARD_STOP <the exact blocker>
```

`python3 bin/wave.py status waves/<name>` reads them:

```text
  ✓ builder-a     DONE          rules v4
  ✗ builder-b     NO DELIVERY   REPORT.md is missing
  ✗ verifier      INCOMPLETE    no verdict for: builder-b
  ✗ consolidator  NO DELIVERY   SUMMARY.md is missing
WAVE NOT COMPLETE (rules v4)
```

States: `DONE`, `NO DELIVERY`, `NO STATUS` (stopped silently), `HARD_STOP` (blocked, and said why), `STALE RULES`
(worked from an older version), `NO RULES LINE`, and for the verifier `INCOMPLETE` (a builder got no verdict).

## Running a wave

```bash
python3 bin/wave.py new waves/2026-w03 --builders pricing-page,faq,onboarding-mail
# edit the TASK section of each waves/2026-w03/<builder>/BRIEF.md

# launch one fresh session per builder, in parallel, with whatever agent CLI you use:
for s in pricing-page faq onboarding-mail; do
  your-agent-cli --prompt "Read and follow waves/2026-w03/$s/BRIEF.md" > "waves/2026-w03/$s/session.log" 2>&1 &
done; wait

# then, each in a NEW session: the verifier, and after it the consolidator
your-agent-cli --prompt "Read and follow waves/2026-w03/verifier/BRIEF.md"
your-agent-cli --prompt "Read and follow waves/2026-w03/consolidator/BRIEF.md"

python3 bin/wave.py status waves/2026-w03
```

`your-agent-cli` is a placeholder. This repo does not call any model.

## Practical notes

- **Pin, do not copy.** A wave records the rules version it started from. Copying the rules into the wave folder
  gives every session a private, ageing copy; that happened once and the consolidator had to flag it.
- **One folder per session** removes most write conflicts. For the few shared things left, use `bin/claim.sh`.
- **Rules can change mid-wave.** The writer bumps, `wave.py status` shows who is on a stale version, and the
  verifier judges against the current one.
- **Size.** The cost of a wave is the verifier's attention. The wave these numbers come from had eleven builders and
  one verifier. The verifier's template puts the decision first because its report is what everyone downstream reads.
