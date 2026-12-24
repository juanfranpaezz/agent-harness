#!/usr/bin/env bash
# One command for everything: versioning tests (bash), tool tests (python unittest), end-to-end quickstart.
# Needs: bash, git, python3, GNU coreutils, flock. No network, no installs.
set -uo pipefail
cd "$(dirname "$0")/.."
F=0
echo "== 1/3 versioning (bash)";  bash tests/test_versioning.sh || F=1
echo "== 2/3 tools (python)";     python3 -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -4; [ "${PIPESTATUS[0]}" = 0 ] || F=1
echo "== 3/3 quickstart (end to end)"; if bash example/quickstart.sh > /dev/null 2>&1; then echo "quickstart OK"; else echo "quickstart FAILED (run: bash example/quickstart.sh)"; F=1; fi
if [ "$F" = 0 ]; then echo "RESULT: ALL PASS"; else echo "RESULT: FAILURES"; fi
exit "$F"
