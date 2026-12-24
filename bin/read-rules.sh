#!/usr/bin/env bash
# Prints the line every agent pastes at the top of its report: which rules version it actually read.
# Usage: bin/read-rules.sh [agent]     (with an agent id, also appends a receipt to sync/read/<agent>.log)
. "$(dirname "$0")/lib.sh"; in_repo
[ -z "${1:-}" ] || safe_name "$1" agent
N=$(current_version); [ "$N" != 0 ] || die "there is no version yet ($RULES/VERSION is missing)"
C=$(git log -1 --format=%h -- "$RULES")
[ -z "$(git status --porcelain -- "$RULES")" ] || echo "WARNING: $RULES/ has uncommitted changes; what you are reading is not exactly v$N" >&2
if git rev-parse -q --verify "refs/tags/$TAGPRE$N" >/dev/null; then
  [ -z "$(git diff --name-only "$TAGPRE$N" HEAD -- "$RULES")" ] || echo "WARNING: $RULES/ changed after tag $TAGPRE$N (someone wrote without creating a version)" >&2
else
  echo "WARNING: tag $TAGPRE$N is missing" >&2
fi
L="Read rules v$N, commit $C"
echo "$L"
if [ -n "${1:-}" ]; then
  mkdir -p "$SYNC/read"
  inside "$SYNC/read/$1.log" "$SYNC/read" && [ ! -L "$SYNC/read/$1.log" ] || die "refusing to write outside $SYNC/read/"
  echo "$(now) · $1 · $L" >> "$SYNC/read/$1.log"
fi
