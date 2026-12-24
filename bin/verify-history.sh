#!/usr/bin/env bash
# Checks that the version history adds up. Read-only. Exit 0 if it does, 1 if it does not.
# Usage: bin/verify-history.sh          (from the repo root)
#        bin/verify-history.sh --pre    (used by the bump before it starts: ignores unsealed work in rules/)
# Looks at: tags rules-v1..vN contiguous · each tag points at a commit "rules vK: ..." whose VERSION says vK ·
#           linear history (vK-1 is an ancestor of vK) · rules/ identical to the last tag · CHANGELOG.md has every
#           version exactly once, newest first, with the same title and approver as the commit of its tag.
. "$(dirname "$0")/lib.sh"; in_repo
N=$(current_version); [ "$N" != 0 ] || die "there is no version yet ($RULES/VERSION is missing)"
C="$RULES/CHANGELOG.md"; F=0
bad(){ F=$((F+1)); echo "  ✗ $*"; }
mapfile -t TAGS < <(git tag -l "$TAGPRE*" | sed "s/^$TAGPRE//" | grep -E '^[0-9]+$' | sort -n)
[ "${#TAGS[@]}" -gt 0 ] || die "there is no $TAGPRE* tag"
MIN=${TAGS[0]}; MAX=${TAGS[-1]}
[ "$MAX" = "$N" ] || bad "$RULES/VERSION says v$N and the highest tag is $TAGPRE$MAX"
[ "${#TAGS[@]}" = $((MAX-MIN+1)) ] || bad "tags are missing between v$MIN and v$MAX (found ${#TAGS[@]}: ${TAGS[*]})"
PREV=""
for k in "${TAGS[@]}"; do
  T="$TAGPRE$k"
  S=$(git log -1 --format=%s "$T")
  V=$(git show "$T:$RULES/VERSION" 2>/dev/null | sed -n '1s/^v\([0-9]*\) .*/\1/p')
  [ "$V" = "$k" ] || bad "$T: in that commit $RULES/VERSION says v${V:-nothing}"
  case "$S" in "rules v$k: "*) ;; *) bad "$T points at commit '$S' (expected 'rules v$k: ...')";; esac
  if [ -n "$PREV" ]; then
    [ "$(git rev-parse "$TAGPRE$PREV^{commit}")" != "$(git rev-parse "$T^{commit}")" ] || bad "$T and $TAGPRE$PREV point at the same commit"
    git merge-base --is-ancestor "$TAGPRE$PREV" "$T" || bad "$T does not come after $TAGPRE$PREV (history is not linear)"
  fi
  if [ -f "$C" ]; then
    CNT=$(grep -Ec "^## .* · v$k( |\$)" "$C" || true)
    if [ "$CNT" != 1 ]; then bad "CHANGELOG.md has $CNT entries for v$k (expected 1)"
    else
      WHAT=$(grep -E "^## .* · v$k( |\$)" "$C"); WHAT="${WHAT#*" · v$k · "}"
      AP=$(awk -v r="^## .* · v$k( |\$)" '$0 ~ r {f=1; next} f && /^## /{exit} f && /^- Approved by: /{sub(/^- Approved by: /,""); sub(/ · Written by: .*/,""); print; exit}' "$C")
      [ "$S" = "rules v$k: $WHAT (approved by $AP)" ] || bad "v$k: CHANGELOG.md says '$WHAT' (approved by $AP) but the tagged commit says '$S'"
    fi
  fi
  PREV=$k
done
if [ -f "$C" ]; then
  VS=$(grep -E '^## ' "$C" | sed -n 's/^## .* · v\([0-9][0-9]*\)\( .*\)\{0,1\}$/\1/p')
  [ -z "$(echo "$VS" | sort | uniq -d)" ] || bad "CHANGELOG.md repeats: v$(echo "$VS" | sort -n | uniq -d | paste -sd' ')"
  [ "$VS" = "$(echo "$VS" | sort -rn)" ] || bad "CHANGELOG.md is not newest-first: $(echo $VS)"
  [ "$(echo "$VS" | head -1)" = "$N" ] || bad "the first CHANGELOG.md entry is not v$N"
else
  bad "$C is missing"
fi
if [ "${1:-}" != "--pre" ] && git rev-parse -q --verify "refs/tags/$TAGPRE$N" >/dev/null; then
  git merge-base --is-ancestor "$TAGPRE$N" HEAD || bad "$TAGPRE$N is not in the history of HEAD"
  [ -z "$(git diff --name-only "$TAGPRE$N" HEAD -- "$RULES")" ] || bad "$RULES/ changed in a commit after $TAGPRE$N (someone wrote without creating a version)"
fi
if [ "$F" != 0 ]; then echo "HISTORY BROKEN: $F problem(s)"; exit 1; fi
echo "history OK: v$MIN to v$MAX, ${#TAGS[@]} tags, linear, no repeats"
