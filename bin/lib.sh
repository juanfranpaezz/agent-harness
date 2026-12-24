# Shared helpers for the versioning scripts. Source with: . "$(dirname "$0")/lib.sh"
# Every script runs from the root of the git repo that holds the rules directory.
set -euo pipefail
RULES="${RULES_DIR:-rules}"        # the versioned single source of truth
SYNC="${SYNC_DIR:-sync}"           # coordination files (claims, read receipts); not versioned
TAGPRE="rules-v"                   # tags are rules-v1, rules-v2, ...
LOCK_WAIT="${LOCK_WAIT:-120}"      # seconds a bump/rollback waits for another one to finish

die(){ echo "ERROR: $*" >&2; exit 1; }
in_repo(){
  git rev-parse --show-toplevel >/dev/null 2>&1 || die "not inside a git repository"
  [ -d "$RULES" ] || die "no $RULES/ here (run this from the repo root)"
}
current_version(){
  [ -f "$RULES/VERSION" ] || { echo 0; return 0; }
  sed -n '1s/^v\([0-9][0-9]*\) .*/\1/p' "$RULES/VERSION" | grep . || die "$RULES/VERSION must start with 'vN · YYYY-MM-DD'"
}
now(){ date '+%Y-%m-%d %H:%M'; }

# A name that is safe to use as a file name (resource of a claim, agent id).
safe_name(){
  local LC_ALL=C
  if [[ "$1" =~ ^[a-z0-9][a-z0-9._-]{0,63}$ ]] && [[ "$1" != *..* ]]; then return 0; fi
  die "invalid $2 name: '$1' (lowercase letters, digits, dot, dash, underscore; no '/' or '..')"
}
# Does path $1, once resolved (symlinks and ..), stay inside directory $2?
inside(){ local r b; r=$(realpath -m -- "$1") && b=$(realpath -m -- "$2") && [[ "$r" == "$b"/* ]]; }

# Cleanup on exit: each script appends commands to ON_EXIT.
ON_EXIT=()
_on_exit(){ local c; for c in "${ON_EXIT[@]:-}"; do [ -z "$c" ] || eval "$c" || true; done; }
trap _on_exit EXIT

# Files that carry a visible version stamp: line 1 'vN · date' of each rules/*.md that already has one
# (never the changelog), and the '%% rules vN · date' comment of every Mermaid diagram.
stampable_files(){
  local f
  for f in "$RULES"/*.md; do
    [ -e "$f" ] || continue
    [ "$f" != "$RULES/CHANGELOG.md" ] || continue
    if sed -n 1p "$f" | grep -Eq '^v[0-9]+ · '; then echo "$f"; fi
  done
  find "$RULES" -name '*.mmd' | LC_ALL=C sort
  return 0
}
# stamp_file FILE "vN · date": atomic rewrite (unique temp file in the same directory + mv).
stamp_file(){
  local f="$1" s="$2" t
  t=$(mktemp "$(dirname "$f")/.stamp.XXXXXX"); ON_EXIT+=("rm -f '$t'")
  case "$f" in
    *.mmd)
      if grep -q '^%% rules v' "$f"; then sed "s|^%% rules v.*|%% rules $s|" "$f" > "$t"
      else { echo "%% rules $s"; cat "$f"; } > "$t"; fi ;;
    *) sed "1s|^v[0-9][0-9]* · .*|$s|" "$f" > "$t" ;;
  esac
  chmod 644 "$t"; mv -f "$t" "$f"
}

# One bump/rollback at a time per repo. flock with a timeout; without flock, a pid file created with
# noclobber (bash opens it with O_EXCL, which is atomic). Deliberately not mkdir: on one coreutils
# implementation we tested, three concurrent mkdir calls on the same path all reported success.
# The lock lives inside .git, so it is never committed. rollback.sh takes it and hands it to its bump.
lock_rules(){
  local f; f="$(git rev-parse --absolute-git-dir)/rules.lock"
  [ "${RULES_LOCK:-}" != "$f" ] || return 0
  if command -v flock >/dev/null 2>&1 && [ -z "${NO_FLOCK:-}" ]; then
    exec 8>>"$f"
    flock -w "$LOCK_WAIT" 8 || die "another bump/rollback is still running after ${LOCK_WAIT}s; nothing was changed. Try again."
  else
    local d="$f.pid" end=$(( $(date +%s) + LOCK_WAIT )) p
    until ( set -C; echo $$ > "$d" ) 2>/dev/null; do
      p=$(cat "$d" 2>/dev/null || true)
      if [ -n "$p" ] && ! kill -0 "$p" 2>/dev/null; then
        die "stale lock from a process that no longer exists (pid $p). Check that no bump is running, then delete: $d"
      fi
      [ "$(date +%s)" -lt "$end" ] || die "another bump/rollback is still running after ${LOCK_WAIT}s; nothing was changed. Try again."
      sleep 0.2
    done
    ON_EXIT+=("[ \"\$(cat '$d' 2>/dev/null)\" = '$$' ] && rm -f '$d'")
  fi
  export RULES_LOCK="$f"
}
