#!/usr/bin/env bash
# Bring rules/ back to the content of an earlier version WITHOUT deleting history: it creates a new version.
# Usage: AGENT=lead bin/rollback.sh v3 "reason" [--approved-by NAME]
. "$(dirname "$0")/lib.sh"; in_repo
HERE="$(cd "$(dirname "$0")" && pwd)"
V="${1:-}"; REASON="${2:-}"
[[ "$V" =~ ^v[0-9]+$ ]] && [ -n "$REASON" ] || die 'usage: AGENT=<writer> rollback.sh vN "reason" [--approved-by NAME]'
T="$TAGPRE${V#v}"; git rev-parse -q --verify "refs/tags/$T" >/dev/null || die "tag $T does not exist"
lock_rules   # the whole rollback (and its bump) runs with the lock held
[ -z "$(git status --porcelain -- "$RULES")" ] && [ -z "$(git diff --cached --name-only)" ] || die "there are uncommitted changes; save or discard them first"
N=$(current_version); [ "${V#v}" -lt "$N" ] || die "v$N is the current version; pick an earlier one"
KEEP=$(mktemp -d); ON_EXIT+=("rm -rf '$KEEP'")
cp "$RULES/CHANGELOG.md" "$RULES/VERSION" "$KEEP/"
CURSTAMP=$(sed -n 1p "$RULES/VERSION")
git rm -rq --cached "$RULES"; rm -rf "$RULES"; git checkout -q "$T" -- "$RULES"   # exact content of vN
cp "$KEEP/CHANGELOG.md" "$KEEP/VERSION" "$RULES/"                                  # changelog and number never go back
# Re-apply today's stamps so the bump sees content changes only (an old stamp alone must not trip the human gate).
while IFS= read -r f; do stamp_file "$f" "$CURSTAMP"; done < <(stampable_files)
shift 2
if ! "$HERE/bump-version.sh" "ROLLBACK to $V (undoes v$N)" "$REASON" "$@"; then
  git reset -q; git checkout -q HEAD -- "$RULES"; git clean -fdq "$RULES"
  die "rollback not done: $RULES/ is still at v$N, untouched"
fi
