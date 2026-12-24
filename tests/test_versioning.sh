#!/usr/bin/env bash
# Tests for the versioning scripts. Every case runs in its own throwaway git repo. No network.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; BIN="$ROOT/bin"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0; OUT=""; RC=0
ok(){ PASS=$((PASS+1)); echo "  ok   $1"; }
ko(){ FAIL=$((FAIL+1)); echo "  FAIL $1"; echo "       rc=$RC out: $(echo "$OUT" | tail -3 | tr '\n' ' ')"; }
t(){ OUT=$("$@" 2>&1); RC=$?; }                               # run, capture output and exit code
yes_(){ local n="$1"; shift; if "$@"; then ok "$n"; else ko "$n"; fi; }
succeeds(){ [ "$RC" = 0 ]; }
fails_with(){ [ "$RC" != 0 ] && echo "$OUT" | grep -q -- "$1"; }
says(){ echo "$OUT" | grep -q -- "$1"; }
repo(){ # fresh repo with the example rules; optional arg: number of versions to seal
  local d; d=$(mktemp -d "$TMP/r.XXXXXX"); cp -r "$ROOT/example/rules" "$d/"; cd "$d" || exit 1
  git init -q -b main; git config user.name T; git config user.email t@example.com
  echo "sync/" > .gitignore; git add .gitignore; git commit -q -m init
  export AGENT=lead; unset NO_FLOCK
  if [ "${1:-0}" -ge 1 ]; then "$BIN/bump-version.sh" "born" "start" --approved-by maintainer >/dev/null 2>&1 || echo "SETUP FAILED"; fi
  if [ "${1:-0}" -ge 2 ]; then echo "13. Ask instead of guessing." >> rules/AGENTS.md; "$BIN/bump-version.sh" "ask" "clarity" >/dev/null 2>&1 || echo "SETUP FAILED"; fi
}
tags(){ git tag -l 'rules-v*' | wc -l | tr -d ' '; }

echo "# bump: first version"
repo
t "$BIN/bump-version.sh" "born" "start";                              yes_ "first version needs a human (everything is new)" fails_with "a human approves this"
yes_ "refused bump leaves no VERSION, tag or staged file" test ! -e rules/VERSION -a "$(tags)" = 0 -a -z "$(git diff --cached --name-only)"
t "$BIN/bump-version.sh" "born" "start" --approved-by nobody;         yes_ "unknown approver is not recorded" fails_with "not in rules/APPROVERS"
t "$BIN/bump-version.sh" "born" "start" --approved-by maintainer;     yes_ "approved first bump creates v1" succeeds
yes_ "VERSION, tag and commit subject agree" test "$(cut -d' ' -f1 rules/VERSION)" = v1 -a "$(tags)" = 1 -a "$(git log -1 --format=%s)" = "rules v1: born (approved by maintainer)"
yes_ "stamp on rules.md, AGENTS.md and the diagram" test "$(sed -n 1p rules/rules.md)" = "$(cat rules/VERSION)" -a "$(sed -n 1p rules/AGENTS.md)" = "$(cat rules/VERSION)" -a "$(grep -c "^%% rules $(cat rules/VERSION)$" rules/flow.mmd)" = 1
yes_ "changelog records who approved and who wrote" grep -q "^- Approved by: maintainer · Written by: lead$" rules/CHANGELOG.md
t "$BIN/bump-version.sh" "again" "nothing";                           yes_ "nothing new is an error, not an empty version" fails_with "nothing new"

echo "# bump: single writer and human gate"
repo 1
echo "13. x" >> rules/AGENTS.md
t env AGENT=builder-a "$BIN/bump-version.sh" "x" "y";                 yes_ "a non-writer is rejected" fails_with "only 'lead' writes"
t env -u AGENT "$BIN/bump-version.sh" "x" "y";                        yes_ "no AGENT set is rejected" fails_with "only 'lead' writes"
yes_ "rejected writer created nothing" test "$(tags)" = 1
t "$BIN/bump-version.sh" "ungated" "docs";                            yes_ "ungated change: the writer seals it alone" succeeds
yes_ "ungated change is logged as approved by the writer" grep -q "^- Approved by: lead · Written by: lead$" rules/CHANGELOG.md
sed -i 's/At most 20/At most 500/' rules/rules.md
t "$BIN/bump-version.sh" "cap" "more";                                yes_ "gated file without approval is refused" fails_with "a human approves this"
yes_ "refusal keeps the edit and unstages it" test "$(grep -c 'At most 500' rules/rules.md)" = 1 -a -z "$(git diff --cached --name-only)" -a "$(tags)" = 2
t "$BIN/bump-version.sh" "cap" "more" --approved-by maintainer;       yes_ "same change with a listed approver passes" succeeds

echo "# bump: attempts to walk around the gate"
repo 1
git mv rules/rules.md rules/rules-new.md 2>/dev/null; sed -i 's/At most 20/At most 500/' rules/rules-new.md
t "$BIN/bump-version.sh" "rename" "tidy";                             yes_ "renaming a gated file does not open the gate" fails_with "a human approves this"
repo 1
: > rules/NEEDS-HUMAN; sed -i 's/At most 20/At most 500/' rules/rules.md
t "$BIN/bump-version.sh" "empty the list" "tidy";                     yes_ "emptying NEEDS-HUMAN in the same bump does not open the gate" fails_with "a human approves this"
repo 1
echo "lead" >> rules/APPROVERS; sed -i 's/At most 20/At most 500/' rules/rules.md
t "$BIN/bump-version.sh" "self" "tidy" --approved-by lead;            yes_ "adding yourself to APPROVERS in the same bump does not count" fails_with "not in rules/APPROVERS"
repo 1
echo "builder-a" > rules/WRITER
t env AGENT=builder-a "$BIN/bump-version.sh" "take over" "tidy";      yes_ "rewriting WRITER in the working tree does not make you the writer" fails_with "only 'lead' writes"
repo 1
echo "13. x" >> rules/AGENTS.md
t "$BIN/bump-version.sh" "back to 12/23 · v9 · cap" "y";              yes_ "'· vN' in the title is rejected (would break the changelog)" fails_with "cannot contain"
t "$BIN/bump-version.sh" "two
lines" "y";                                                           yes_ "multi-line title is rejected" fails_with "single line"
t "$BIN/bump-version.sh" 'x $(touch PWNED) `touch PWNED2`' "y";       yes_ "shell metacharacters in the title are inert" test "$RC" = 0 -a ! -e PWNED -a ! -e PWNED2

echo "# bump: the consistency check is part of the bump"
repo 1
echo "14. See VOL-9." >> rules/AGENTS.md; BEFORE=$(cat rules/AGENTS.md)
t "$BIN/bump-version.sh" "dangling" "docs";                           yes_ "dangling rule reference blocks the version" fails_with "was NOT created"
yes_ "failed check restores every stamped file and keeps the edit" test "$(cat rules/AGENTS.md)" = "$BEFORE" -a "$(cut -d' ' -f1 rules/VERSION)" = v1 -a "$(tags)" = 1 -a "$(grep -c '· v2 ·' rules/CHANGELOG.md)" = 0
repo 1
cp rules/rules.md rules/rules.md.bak-old
t "$BIN/bump-version.sh" "backup" "safety";                           yes_ "a .bak copy inside rules/ blocks the version" fails_with "backup or dated copy"
repo 1
echo "13. x" >> rules/AGENTS.md; echo stray > outside.txt; git add outside.txt
t "$BIN/bump-version.sh" "x" "y";                                     yes_ "staged files outside rules/ are refused" fails_with "staged files outside"

echo "# verify-history"
repo 2
t "$BIN/verify-history.sh";                                           yes_ "healthy history passes" says "history OK: v1 to v2, 2 tags"
git tag -d rules-v1 >/dev/null; echo "13b" >> rules/AGENTS.md; "$BIN/bump-version.sh" a b >/dev/null 2>&1; git tag rules-v5
t "$BIN/verify-history.sh";                                           yes_ "a gap in the tags is detected" fails_with "HISTORY BROKEN"
repo 2
echo "sneaky" >> rules/AGENTS.md; git commit -qam "quick fix"
t "$BIN/verify-history.sh";                                           yes_ "a commit to rules/ without a version is detected" fails_with "someone wrote without creating a version"
t "$BIN/read-rules.sh";                                               yes_ "read-rules warns about it too" says "changed after tag"
repo 2
sed -i 's/· v2 · ask/· v2 · something else/' rules/CHANGELOG.md; git commit -qam "rewrite history"
t "$BIN/verify-history.sh";                                           yes_ "a changelog title that differs from the tagged commit is detected" fails_with "but the tagged commit says"
repo 2
git tag -f rules-v2 rules-v1 >/dev/null
t "$BIN/verify-history.sh";                                           yes_ "a moved tag is detected" fails_with "HISTORY BROKEN"
echo "13c" >> rules/AGENTS.md
t "$BIN/bump-version.sh" "on top" "of a broken history";              yes_ "bump refuses to build on a broken history" fails_with "history"

echo "# rollback"
repo 1
V1=$(git show rules-v1:rules/checks.json)
sed -i 's/"max_batch": 20/"max_batch": 200/' rules/checks.json; "$BIN/bump-version.sh" "cap 200" "backlog" --approved-by maintainer >/dev/null 2>&1
echo "13. y" >> rules/AGENTS.md; "$BIN/bump-version.sh" "note" "docs" >/dev/null 2>&1
t "$BIN/rollback.sh" v1 "cap was wrong";                              yes_ "rollback over a gated file needs a human again" fails_with "rollback not done"
yes_ "failed rollback leaves v3 untouched and clean" test "$(cut -d' ' -f1 rules/VERSION)" = v3 -a -z "$(git status --porcelain -- rules)"
t "$BIN/rollback.sh" v1 "cap was wrong" --approved-by maintainer;     yes_ "approved rollback succeeds" succeeds
yes_ "rollback is a NEW version with the old content" test "$(cut -d' ' -f1 rules/VERSION)" = v4 -a "$(cat rules/checks.json)" = "$V1" -a "$(grep -c '^13. y' rules/AGENTS.md)" = 0
yes_ "no history was deleted (4 tags, changelog keeps v2 and v3)" test "$(tags)" = 4 -a "$(grep -c '^## .* · v[23] · ' rules/CHANGELOG.md)" = 2
t "$BIN/verify-history.sh";                                           yes_ "history still adds up after the rollback" succeeds
t "$BIN/rollback.sh" v4 "same";                                       yes_ "rolling back to the current version is refused" fails_with "current version"
t "$BIN/rollback.sh" v9 "nope";                                       yes_ "rolling back to a version that never existed is refused" fails_with "does not exist"
echo dirty >> rules/AGENTS.md
t "$BIN/rollback.sh" v2 "dirty";                                      yes_ "rollback with uncommitted changes is refused" fails_with "uncommitted changes"
repo 2
echo "13. z" >> rules/AGENTS.md; "$BIN/bump-version.sh" "z" "docs" >/dev/null 2>&1
t "$BIN/rollback.sh" v2 "ungated only";                               yes_ "rollback of an ungated change needs no human (old stamps do not trip the gate)" succeeds

echo "# concurrency: one bump at a time"
for mode in flock noflock; do
  repo 1; [ "$mode" = flock ] || export NO_FLOCK=1
  for i in 1 2 3 4; do ( echo "note $i" > "rules/note-$i.txt"; "$BIN/bump-version.sh" "note $i" "parallel" > "$TMP/c$i.out" 2>&1 ) & done; wait
  OKS=$(cat "$TMP"/c[1-4].out | grep -c '^OK rules v'); NOTHING=$(cat "$TMP"/c[1-4].out | grep -c 'nothing new'); unset NO_FLOCK
  t "$BIN/verify-history.sh"
  yes_ "4 bumps at once ($mode): history adds up" succeeds
  yes_ "4 bumps at once ($mode): each ends as a version or 'nothing new' ($OKS + $NOTHING = 4), one tag per version" test "$OKS" -ge 1 -a $((OKS+NOTHING)) = 4 -a "$(tags)" = $((OKS+1))
  yes_ "4 bumps at once ($mode): all four files are sealed, tree clean" test "$(git ls-files rules | grep -c 'note-')" = 4 -a -z "$(git status --porcelain -- rules)"
done
repo 1; echo "13. x" >> rules/AGENTS.md
( exec 8>>"$(git rev-parse --absolute-git-dir)/rules.lock"; flock 8; sleep 3 ) &
sleep 0.5; t env LOCK_WAIT=1 "$BIN/bump-version.sh" "x" "y"; wait
yes_ "a bump that cannot get the lock gives up without changing anything" test "$RC" != 0 -a "$(tags)" = 1

echo "# read-rules and claims"
repo 2
t "$BIN/read-rules.sh" builder-a;                                     yes_ "read-rules prints the line for the report" says "^Read rules v2, commit [0-9a-f]\{7,\}$"
yes_ "read receipt is logged" grep -q "builder-a · Read rules v2" sync/read/builder-a.log
t "$BIN/read-rules.sh" ../../etc/x;                                   yes_ "read-rules rejects a path as agent name" fails_with "invalid agent name"
echo "edit" >> rules/AGENTS.md
t "$BIN/read-rules.sh";                                               yes_ "read-rules warns when rules/ has unsealed edits" says "uncommitted changes"
t "$BIN/claim.sh" take board builder-a 10;                            yes_ "claim: take" says "OK: board belongs to builder-a"
t "$BIN/claim.sh" take board builder-b;                               yes_ "claim: second agent is told it is busy" fails_with "BUSY"
t "$BIN/claim.sh" release board builder-b;                            yes_ "claim: only the holder can release" fails_with "belongs to builder-a"
t "$BIN/claim.sh" release board builder-a;                            yes_ "claim: release" says "is free"
"$BIN/claim.sh" take board builder-a 0 >/dev/null 2>&1
t "$BIN/claim.sh" take board builder-b;                               yes_ "claim: an expired claim can be taken over" says "OK: board belongs to builder-b"
t "$BIN/claim.sh" take ../../x builder-a;                             yes_ "claim: path traversal in the resource is rejected" fails_with "invalid resource name"
t "$BIN/claim.sh" take board2 builder-a '1; touch PWNED';             yes_ "claim: minutes must be a number" test "$RC" != 0 -a ! -e PWNED
mkdir -p "$TMP/elsewhere"; rm -rf sync/claims; ln -s "$TMP/elsewhere" sync/claims
t "$BIN/claim.sh" take board builder-a;                               yes_ "claim: refuses to write through a symlink" test "$RC" != 0 -a -z "$(ls -A "$TMP/elsewhere")"
rm -f sync/claims
for i in $(seq 1 20); do "$BIN/claim.sh" take race "agent-$i" > "$TMP/k$i.out" 2>&1 & done; wait
yes_ "claim: 20 agents at once, exactly one wins" test "$(cat "$TMP"/k*.out | grep -c '^OK: race')" = 1

echo "versioning: $PASS passed, $FAIL failed"
[ "$FAIL" = 0 ]
