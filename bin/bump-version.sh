#!/usr/bin/env bash
# Turn whatever is in rules/ into the next version: gate, stamp, log, check, commit, tag, verify.
# Usage: AGENT=lead bin/bump-version.sh "what changed" "why" [--approved-by NAME]
# - Only the single writer (rules/WRITER as of the last sealed version) may run it.
# - If the change touches a path listed in rules/NEEDS-HUMAN (money, external text, volume...),
#   it requires --approved-by with a name from rules/APPROVERS (as of the last sealed version).
# - One at a time: takes a lock (waits up to LOCK_WAIT seconds). Verifies the history before and after.
. "$(dirname "$0")/lib.sh"; in_repo
HERE="$(cd "$(dirname "$0")" && pwd)"
USAGE='usage: AGENT=<writer> bump-version.sh "what changed" "why" [--approved-by NAME]'
WHAT="${1:-}"; WHY="${2:-}"
[ -n "$WHAT" ] && [ -n "$WHY" ] || die "$USAGE"
case "$WHAT$WHY" in *$'\n'*) die "'what' and 'why' must each be a single line";; esac
if printf '%s %s' "$WHAT" "$WHY" | grep -Eq '·[[:space:]]*v[0-9]+'; then
  die "'what' and 'why' cannot contain '· vN' (it would break changelog parsing): write 'version N'"
fi
HUMAN=""
if [ -n "${3:-}" ]; then [ "$3" = "--approved-by" ] || die "$USAGE"; HUMAN="${4:?missing approver name}"; fi

lock_rules   # from here to the end, nobody else creates a version in this repo
[ -z "$(git diff --cached --name-only | grep -v "^$RULES/" || true)" ] || die "there are staged files outside $RULES/; commit them separately first"
N=$(current_version); M=$((N+1)); BASE=""; C="$RULES/CHANGELOG.md"
if [ "$N" != 0 ]; then
  BASE="$TAGPRE$N"
  git rev-parse -q --verify "refs/tags/$BASE" >/dev/null || die "tag $BASE is missing"
  git merge-base --is-ancestor "$BASE" HEAD || die "tag $BASE is not in this branch's history: refusing to build on a bent history"
fi
# Trust is anchored at the last sealed version: writer and approvers are read from there, not from the working tree.
sealed(){ if [ -n "$BASE" ]; then git show "$BASE:$RULES/$1" 2>/dev/null || true; else cat "$RULES/$1" 2>/dev/null || true; fi; }
WRITER=$(sealed WRITER | grep -v '^#' | head -n1 || true)
[ -n "$WRITER" ] || die "missing $RULES/WRITER (one line: the id of the single writer)"
[ "${AGENT:-}" = "$WRITER" ] || die "only '$WRITER' writes in $RULES/ (you are '${AGENT:-no AGENT set}'). Leave your change in proposals/${AGENT:-agent}/"
APPROVERS=$(sealed APPROVERS | grep -v '^#' | grep . || true)
if [ -n "$HUMAN" ] && ! echo "$APPROVERS" | grep -Fxq -- "$HUMAN"; then
  die "'$HUMAN' is not in $RULES/APPROVERS (as of ${BASE:-the working tree}): not recording that approval"
fi
if git rev-parse -q --verify "refs/tags/$TAGPRE$M" >/dev/null; then die "tag $TAGPRE$M already exists but $RULES/VERSION says v$N: bent history, nothing changed (run verify-history.sh)"; fi
if [ -f "$C" ] && grep -Eq "^## .* · v$M( |\$)" "$C"; then die "$C already has an entry for v$M but $RULES/VERSION says v$N: not duplicating it (run verify-history.sh)"; fi
if [ "$N" != 0 ]; then
  V0=$("$HERE/verify-history.sh" --pre 2>&1) || { echo "$V0" >&2; die "the history was already broken: not stacking a version on top. Fix it first (see above)."; }
fi

git add -A "$RULES"
if [ -n "$BASE" ]; then CHANGED=$(git diff --cached --no-renames --name-only "$BASE" -- "$RULES")
else CHANGED=$(git diff --cached --name-only -- "$RULES"; git ls-files "$RULES"); fi
[ -n "$CHANGED" ] || die "nothing new in $RULES/ since v$N"

# Human gate. The gate files themselves are always gated, so emptying the list in the same bump does not
# open the gate; --no-renames above means a renamed gated file still shows up under its old path.
PATTERNS=$( { cat "$RULES/NEEDS-HUMAN" 2>/dev/null || true; printf '^%s/(NEEDS-HUMAN|APPROVERS|WRITER)$\n' "$RULES"; } | grep -v '^#' | grep . | LC_ALL=C sort -u)
TOUCHED=$(echo "$CHANGED" | LC_ALL=C sort -u | grep -E -f <(echo "$PATTERNS") || true)
if [ -n "$TOUCHED" ] && [ -z "$HUMAN" ]; then
  git reset -q
  die "a human approves this (gated paths: $(echo $TOUCHED)). Once they say OK: --approved-by <name from $RULES/APPROVERS>"
fi
APPROVER="${HUMAN:-$WRITER}"

# Copy of each file BEFORE stamping it; if the check fails, exactly those are restored and nothing else.
BK=$(mktemp -d); ON_EXIT+=("rm -rf '$BK'"); SEALED=()
save(){ SEALED+=("$1"); mkdir -p "$BK/$(dirname "$1")"; if [ -e "$1" ]; then cp -p "$1" "$BK/$1"; fi; }
undo(){ local f; git reset -q; for f in "${SEALED[@]}"; do if [ -e "$BK/$f" ]; then cp -p "$BK/$f" "$f"; else rm -f "$f"; fi; done; }
write(){ local t; t=$(mktemp "$(dirname "$1")/.write.XXXXXX"); ON_EXIT+=("rm -f '$t'"); cat > "$t"; chmod 644 "$t"; mv -f "$t" "$1"; }
STAMP="v$M · $(date +%Y-%m-%d)"
save "$RULES/VERSION"; echo "$STAMP" | write "$RULES/VERSION"
while IFS= read -r f; do save "$f"; stamp_file "$f" "$STAMP"; done < <(stampable_files)
# Changelog: newest first.
FILES=$(echo "$CHANGED" | LC_ALL=C sort -u | sed "s|^$RULES/||" | grep -v '^VERSION$' | paste -sd, | sed 's/,/, /g')
ENTRY="## $(date +%Y-%m-%d) · v$M · $WHAT"$'\n'"- Why: $WHY"$'\n'"- Approved by: $APPROVER · Written by: $AGENT"$'\n'"- Files: $FILES"$'\n'
save "$C"; [ -f "$C" ] || printf '# Changelog · newest first\n\n' | write "$C"
{ sed -n '1,/^## /{/^## /!p}' "$C"; echo "$ENTRY"; sed -n '/^## /,$p' "$C"; } | write "$C"

# Consistency check before sealing: if it fails there is no version.
if ! python3 "$HERE/check.py" rules "$RULES"; then
  undo; die "consistency check failed: v$M was NOT created ($RULES/ is as you left it, changes uncommitted)"
fi
git add -- "${SEALED[@]}"   # only what was stamped + what was already staged: edits made meanwhile wait for the next version
if ! git commit -q -m "rules v$M: $WHAT (approved by $APPROVER)"; then
  undo; die "git commit failed: v$M was NOT created (is git user.name / user.email set?)"
fi
git tag "$TAGPRE$M"
# Post-bump verification: version = tag, tag points at this commit, linear history, changelog without repeats.
if ! V=$("$HERE/verify-history.sh" 2>&1); then
  echo "$V" >&2
  echo "ERROR: v$M was created but the history does NOT add up. Do NOT push. To undo: git tag -d $TAGPRE$M && git reset --soft HEAD~1" >&2
  exit 3
fi
echo "OK rules v$M, commit $(git log -1 --format=%h), tag $TAGPRE$M · $V"
