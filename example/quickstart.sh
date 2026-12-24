#!/usr/bin/env bash
# Walks through the whole harness in a throwaway git repo. Touches nothing outside a temporary directory,
# uses no network, sends nothing. Usage: bash example/quickstart.sh [--keep]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; BIN="$ROOT/bin"
DEMO="$(mktemp -d)"; [ "${1:-}" = "--keep" ] || trap 'rm -rf "$DEMO"' EXIT
step(){ printf '\n\033[1m== %s\033[0m\n' "$*"; }
show(){ local s="$*"; printf '$ %s\n' "${s//$ROOT\//}"; }       # print commands relative to the repo
run(){ show "$@"; "$@"; }                                   # must succeed
refused(){ show "$@"; if "$@"; then echo "UNEXPECTED: that should have been stopped"; exit 1; else echo "(stopped, exit $?: this is the harness working)"; fi; }

cp -r "$ROOT/example/rules" "$ROOT/example/drafts" "$ROOT/example/deliverables" "$DEMO/"
cd "$DEMO"; git init -q -b main; git config user.name "Demo"; git config user.email "demo@example.com"
printf 'sync/\noutbox/\n' > .gitignore; git add .gitignore; git commit -q -m "demo repo"
export AGENT=lead

step "1. Seal the first version of the rules (everything is new, so a person signs off)"
refused "$BIN/bump-version.sh" "Rules are born" "one source of truth"
run "$BIN/bump-version.sh" "Rules are born" "one source of truth" --approved-by maintainer

step "2. Every agent states which version it read"
run "$BIN/read-rules.sh" builder-a

step "3. Single writer: a builder cannot change the rules"
echo "13. Builders may also edit this file." >> rules/AGENTS.md
refused env AGENT=builder-a "$BIN/bump-version.sh" "Let builders write" "faster"
git checkout -q -- rules/AGENTS.md

step "4. An ungated change: the writer seals it alone, and it is logged"
echo "13. When in doubt, ask in your report instead of guessing." >> rules/AGENTS.md
run "$BIN/bump-version.sh" "AGENTS: ask instead of guessing" "two builders guessed differently"

step "5. A gated change (volume cap 20 → 200) stops until a person approves"
sed -i 's/"max_batch": 20/"max_batch": 200/' rules/checks.json
sed -i 's/At most 20 notices per batch/At most 200 notices per batch/' rules/rules.md
refused "$BIN/bump-version.sh" "Raise the batch cap to 200" "backlog"
run "$BIN/bump-version.sh" "Raise the batch cap to 200" "backlog" --approved-by maintainer

step "6. The consistency check blocks a version that contradicts itself"
echo "14. See VOL-9 for the weekend cap." >> rules/AGENTS.md
refused "$BIN/bump-version.sh" "Mention the weekend cap" "docs"
git checkout -q -- rules/AGENTS.md

step "7. Roll back the cap without deleting history (v4 = content of v2)"
run "$BIN/rollback.sh" v2 "cap of 200 was a mistake" --approved-by maintainer
run "$BIN/verify-history.sh"
run sed -n '1,12p' rules/CHANGELOG.md

step "8. Scan a work product against the rules"
refused python3 "$BIN/check.py" scan deliverables

step "9. Preflight before anything leaves: every failure names its rule and its fix"
refused python3 "$BIN/outbox.py" prepare --batch drafts/batch-bad.json

step "10. A clean batch is prepared, and the harness stops for a person"
run python3 "$BIN/outbox.py" prepare --batch drafts/batch-good.json
H8=$(python3 -c 'import json;print(json.load(open("outbox/notices-001/manifest.json"))["sha256"][:8])')
refused python3 "$BIN/outbox.py" send outbox/notices-001

step "11. The approval is bound to the exact bytes: edit after approval and the send is refused"
run python3 "$BIN/outbox.py" approve outbox/notices-001 --by maintainer --confirm "$H8"
cp outbox/notices-001/batch.json outbox/keep.json
sed -i 's/6:00 to 7:00/6:00 to 9:00/' outbox/notices-001/batch.json
refused python3 "$BIN/outbox.py" send outbox/notices-001
mv outbox/keep.json outbox/notices-001/batch.json

step "12. Approved and untouched: the (dry-run) sender runs once, and only once"
run python3 "$BIN/outbox.py" send outbox/notices-001
refused python3 "$BIN/outbox.py" send outbox/notices-001
run cat outbox/notices-001/sent.log

step "13. A wave: two builders, one verifier, one consolidator; the protocol is checked mechanically"
run python3 "$BIN/wave.py" new waves/w1 --builders builder-a,builder-b
printf 'Read rules v4, commit demo\n\n# Report\nBuilt the notices.\n\nSTATUS: DONE\n' > waves/w1/builder-a/REPORT.md
printf 'Read rules v4, commit demo\n\n# Verification\n| builder-a | APPLY |\n\nSTATUS: DONE\n' > waves/w1/verifier/VERIFICATION.md
refused python3 "$BIN/wave.py" status waves/w1

step "14. Shared resources without a single owner use a claim with expiry"
run "$BIN/claim.sh" take status-board builder-a 10
refused "$BIN/claim.sh" take status-board builder-b
run "$BIN/claim.sh" release status-board builder-a

printf '\nQUICKSTART OK: 14 steps, %s versions sealed, nothing left the machine.\n' "$(git tag -l 'rules-v*' | wc -l | tr -d ' ')"
