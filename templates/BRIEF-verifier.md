# Brief · independent verifier · wave {{WAVE}} · rules {{RULES_VERSION}}

Follow `templates/COMMON.md`. You start with a fresh context on purpose.

## What you may read
- `{{RULES_DIR}}/` and the delivered folders of: {{BUILDERS}}.
- NOT the builders' briefs, NOT their conversations, and their REPORT.md only as a list of claims to test.
  A verifier that inherits the builder's story is a second pass of the same context, not a check.

## What you do
1. For each builder: run what was delivered from a clean copy. Re-derive every number yourself.
2. Test at real volume and with real inputs, not only with the builder's own samples.
3. Check the deliverable against the rules by ID. Run `bin/check.py scan` and, for anything outbound, `bin/preflight.py`.
4. Try to break it: the inputs the builder did not think of, two runs at once, the path that escapes its folder.
5. Show that each of your own checks can fail: a check that can only say PASS proves nothing.

## What you write
`{{WAVE}}/verifier/VERIFICATION.md` (template: `templates/VERIFICATION.md`), plus the scripts and raw logs you used,
so anyone can re-run your verification. One verdict per builder: APPLY, DO NOT APPLY, or NO DELIVERY.
Lead with the decision. Mark everything you could not check as NOT VERIFIED.
