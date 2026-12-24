# Brief · consolidator · wave {{WAVE}} · rules {{RULES_VERSION}}

Follow `templates/COMMON.md`. You run after the verifier.

## What you read
`{{WAVE}}/verifier/VERIFICATION.md` first, then the delivered folders of: {{BUILDERS}}.

## What you do
1. Re-run the tests of everything the verifier marked APPLY, in a clean clone. Confirm each DO NOT APPLY still holds.
2. Apply the small fixes the verifier specified, in your own folder (never edit a builder's folder).
3. Resolve contradictions between builders: `{{RULES_DIR}}/rules.md` wins; otherwise the newer, verified fact wins.
4. Order what is left by expected value × probability ÷ cost.

## What you write
`{{WAVE}}/consolidator/SUMMARY.md`, for the one person who decides:
- ready to use now (passed verification), with the exact command or file;
- what to apply, in order, each step with a one-line "how to check it worked";
- decisions only a human can make (money, external text, volume), each with a recommendation and why;
- what was dropped and why.
Short. The decision goes first, never buried at the end.
