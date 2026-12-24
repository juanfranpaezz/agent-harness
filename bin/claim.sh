#!/usr/bin/env bash
# A claim (advisory lock with expiry) for shared things that do NOT have a single owner: a spreadsheet,
# a status file, "who is publishing right now". Lives in sync/claims/.
# Usage: bin/claim.sh take <resource> <agent> [minutes=30] | bin/claim.sh release <resource> <agent> | bin/claim.sh list
# Look-and-write happens under flock: if two ask at once, exactly one wins. An expired claim can be taken over.
# Never writes outside sync/claims/: names are restricted and the resolved path is checked (symlinks included).
. "$(dirname "$0")/lib.sh"
ACT="${1:-list}"; R="${2:-}"; A="${3:-}"; MIN="${4:-30}"
case "$ACT" in
  list) ;;
  take|release)
    [ -n "$R" ] && [ -n "$A" ] || die "usage: claim.sh $ACT <resource> <agent>$([ "$ACT" = take ] && echo ' [minutes]')"
    safe_name "$R" resource; safe_name "$A" agent
    [[ "$MIN" =~ ^[0-9]{1,5}$ ]] || die "minutes must be a number (e.g. 30), not '$MIN'" ;;
  *) die "usage: claim.sh take|release|list" ;;
esac
[ ! -L "$SYNC/claims" ] || die "$SYNC/claims is a symlink: refusing to write there"
D="$SYNC/claims"; mkdir -p "$D"; L="$D/$R.claim"
[ "$(realpath -m -- "$D")" = "$(realpath -m -- "$SYNC")/claims" ] || die "$D does not resolve inside $SYNC/: refusing to write there"
[ ! -L "$D/.mutex" ] || die "$D/.mutex is a symlink: delete it"
if [ "$ACT" != list ]; then
  [ ! -L "$L" ] || die "$L is a symlink: not touching it. Delete it by hand."
  inside "$L" "$D" || die "claim '$R' falls outside $D/: refusing to write there"
fi
exec 9>>"$D/.mutex"; flock -w 10 9 || die "could not read the claims (another process is stuck); try again"
load(){ WHO=$(sed -n 1p "$1"); SINCE=$(sed -n 2p "$1"); UNTIL=$(sed -n 3p "$1"); [[ "$UNTIL" =~ ^[0-9]+$ ]] || UNTIL=0; }
case "$ACT" in
  list)
    n=0
    for l in "$D"/*.claim; do
      [ -f "$l" ] && [ ! -L "$l" ] || continue
      n=1; load "$l"; e="active"; [ "$(date +%s)" -lt "$UNTIL" ] || e="EXPIRED"
      echo "$(basename "$l" .claim): $WHO since $SINCE ($e, until $(date -d @"$UNTIL" +%H:%M))"
    done
    [ "$n" = 1 ] || echo "no claims" ;;
  take)
    if [ -f "$L" ]; then
      load "$L"
      if [ "$(date +%s)" -lt "$UNTIL" ]; then
        if [ "$WHO" = "$A" ]; then echo "already yours: $R"; exit 0; fi
        die "BUSY: $R is held by $WHO since $SINCE (until $(date -d @"$UNTIL" +%H:%M)). Do not write."
      fi
      echo "NOTE: expired claim of $WHO; taking it over" >&2
    fi
    T=$(mktemp "$D/.$R.XXXXXX"); ON_EXIT+=("rm -f '$T'")
    printf '%s\n%s\n%s\n' "$A" "$(now)" "$(( $(date +%s) + MIN*60 ))" > "$T"; chmod 644 "$T"; mv -f "$T" "$L"
    echo "OK: $R belongs to $A for $MIN min" ;;
  release)
    [ -f "$L" ] || { echo "already free: $R"; exit 0; }
    load "$L"; [ "$WHO" = "$A" ] || die "$R belongs to $WHO, not $A"
    rm -f "$L"; echo "OK: $R is free" ;;
esac
