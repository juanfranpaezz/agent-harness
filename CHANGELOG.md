# Changelog

Newest first. This is the changelog of the harness itself; an adopting project's rules have their own in `rules/CHANGELOG.md`.

## 0.1.2 · 2026-12-24

Two sentences in `docs/` corrected after a second independent audit. No change in behaviour.

- `docs/wave-pattern.md`: three of the four stopped deliverables had been reported as finished and tested; the fourth had not finished.
- `docs/design.md`: concurrent bumps produced a duplicated changelog entry and a tag whose commit did not match its entry (not two tags on one commit).

## 0.1.1 · 2026-12-24

Corrections after an independent audit of 0.1.0. No change in behaviour.

- README: the two failures found in the versioning scripts are described as they were reported; a few statements narrowed to what was measured (Python version tested, what the consistency check scanned).
- `tests/mutations.py`: 17 mutations, each switching off one control, to show the tests can fail. One test that accepted a crash as a pass was made stricter.

## 0.1.0 · 2026-12-24

First public version: a generalised rewrite of a harness used in a private project.

- Versioning: `bump-version.sh`, `verify-history.sh`, `rollback.sh`, `read-rules.sh`, with a per-repository lock.
- Single writer and human gate on listed paths, with trust anchored at the last sealed version.
- `check.py`: structural check of the rules directory and scan of work products against machine-checkable rules.
- `preflight.py` and `outbox.py`: checks before an outward action, and approval bound to content hash and rules version.
- `wave.py`: scaffold and audit of the builders → verifier → consolidator pattern, with templates.
- `claim.sh`: advisory locks with expiry for shared resources.
- Invented example project, a 14-step quickstart, 64 versioning checks and 42 tool tests, CI workflow.
