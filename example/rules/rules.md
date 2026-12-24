v0 · unversioned

# rules.md · the single source of rules

One copy of every rule. If another file says something different, this file wins and the writer is told.
Every rule has a stable ID and says where it came from in [brackets]. Retired rules stay, struck through, so old
references still resolve. All data in this example is invented: "Example Co" sends service notices to its customers.

## 1. Outbound messages

- **MSG-1** Every notice ends with the support footer, verbatim: "Questions? Just reply to this message." [maintainer, kickoff]
- **MSG-2** Plain language. A notice is read by someone who does not work in tech: no internal jargon. [maintainer, kickoff]
- **MSG-3** Length: 40 to 120 words. [first test batch]
- **MSG-4** No unfilled placeholders, ever. [first test batch]
- **MSG-5** A notice names its own recipient, exactly as on record, and nobody else's. [mix-up caught in review]
- **MSG-6** Subject: 70 characters at most, and never a fake "Re:" or "Fwd:". [maintainer, kickoff]
- **MSG-7** ~~Notices may offer a goodwill credit for downtime.~~ RETIRED, replaced by MNY-1. [maintainer]

## 2. Money

- **MNY-1** Agents never promise refunds, credits, discounts or prices. Anything about money is written by a person. [maintainer]

## 3. Volume

- **VOL-1** At most 20 notices per batch. [maintainer, kickoff]
- **VOL-2** One notice per recipient per batch. [maintainer, kickoff]
- **VOL-3** Recipients must be on an allowlisted domain; test data can never reach a real inbox. [maintainer, kickoff]

## 4. Actions

- **ACT-1** Nothing leaves without a person approving that exact batch. An approval covers the bytes it was given for. [maintainer, kickoff]
- **ACT-2** If a customer replies, no agent answers: alert a person and leave a draft. [maintainer, kickoff]
- **ACT-3** An approval is void once the rules version changes: prepare and approve again. [design review]

## 5. Governance

- **GOV-1** One writer for this directory. Everyone else leaves proposals in their own folder. [design review]
- **GOV-2** Changes that touch money, external text or volume need a named human approver. [maintainer, kickoff]
- **GOV-3** Link, do not copy: other files cite a rule by ID instead of repeating its text. [stale copy found in review]
- **GOV-4** Never stop silently: a blocked task ends with the exact blocker written down. [maintainer, kickoff]
- **GOV-5** Every report starts with the rules version its author read. [design review]
- **GOV-6** The agent that builds something never signs it off: an independent verifier re-derives the result. [design review]
