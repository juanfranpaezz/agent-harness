#!/usr/bin/env python3
"""Can the tests fail? Break one control at a time in a throwaway copy and run the whole suite.

Usage: python3 tests/mutations.py [-j JOBS]
Each mutant is a copy of the repo with ONE check switched off. A mutant is "caught" when tests/run.sh
exits non-zero on it. Exit 0 if the untouched copy passes and every mutant is caught, 1 otherwise.
Not part of tests/run.sh: it runs the suite once per mutant (a few minutes). Stdlib only, no network.
"""
import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (what is switched off, file, exact text to find once, replacement)
MUTANTS = [
    ("bump: single-writer check", "bin/bump-version.sh",
     '[ "${AGENT:-}" = "$WRITER" ] || die', 'true || die'),
    ("bump: human gate on listed paths", "bin/bump-version.sh",
     'if [ -n "$TOUCHED" ] && [ -z "$HUMAN" ]; then', 'if false; then'),
    ("bump: approver must be listed", "bin/bump-version.sh",
     'if [ -n "$HUMAN" ] && ! echo "$APPROVERS"', 'if false && ! echo "$APPROVERS"'),
    ("bump: renamed gated file still gated", "bin/bump-version.sh",
     ' --no-renames --name-only', ' --name-only'),
    ("bump: gate files are always gated", "bin/bump-version.sh",
     '(NEEDS-HUMAN|APPROVERS|WRITER)$', '(NEVER-MATCHES)$'),
    ("bump: title with a version marker is rejected", "bin/bump-version.sh",
     "grep -Eq '·[[:space:]]*v[0-9]+'; then", "false; then"),
    ("bump: consistency check before sealing", "bin/bump-version.sh",
     'if ! python3 "$HERE/check.py" rules "$RULES"; then', 'if false; then'),
    ("lock: one bump at a time", "bin/lib.sh",
     'flock -w "$LOCK_WAIT" 8 || die', 'true || die'),
    ("verify-history: one changelog entry per version", "bin/verify-history.sh",
     'if [ "$CNT" != 1 ]; then', 'if false; then'),
    ("claim: a live claim blocks others", "bin/claim.sh",
     '      if [ "$(date +%s)" -lt "$UNTIL" ]; then\n        if [ "$WHO" = "$A" ]', '      if false; then\n        if [ "$WHO" = "$A" ]'),
    ("check: a file citing an undefined rule", "bin/check.py",
     'if rid not in rules:', 'if False:'),
    ("preflight: volume cap", "bin/preflight.py",
     'if cap is not None and len(drafts) > cap:', 'if False:'),
    ("preflight: allowed recipient domains", "bin/preflight.py",
     'if allowed and not any(', 'if False and not any('),
    ("outbox: approver must be listed", "bin/outbox.py",
     'if a.by not in approvers:', 'if False:'),
    ("outbox: content changed after approval", "bin/outbox.py",
     'if sha256(path) != m["approval"]["sha256"]:', 'if False:'),
    ("outbox: rules changed after approval", "bin/outbox.py",
     'if current != m["approval"]["rules_version"]:', 'if False:'),
    ("wave: verifier must cover every builder", "bin/wave.py",
     'if uncovered:', 'if False:'),
]


def run_one(work, i, mutant):
    """Returns (caught, evidence line)."""
    d = os.path.join(work, "m%02d" % i)
    shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    if mutant:
        _, rel, old, new = mutant
        p = os.path.join(d, rel)
        with open(p, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            return None, "mutation does not apply any more (found %d times): update tests/mutations.py" % text.count(old)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))
    r = subprocess.run(["bash", "tests/run.sh"], cwd=d, capture_output=True, text=True)
    lines = (r.stdout + r.stderr).splitlines()
    signs = [l.strip() for l in lines if l.strip().startswith(("FAIL", "FAIL:", "ERROR:", "quickstart FAILED"))]
    return r.returncode != 0, (signs[0] if signs else lines[-1] if lines else "")[:110]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", "--jobs", type=int, default=4)
    a = ap.parse_args()
    work = tempfile.mkdtemp(prefix="mutants.")
    try:
        failed, _ = run_one(work, 0, None)
        if failed:
            print("the untouched copy does not pass tests/run.sh: fix that first")
            return 1
        print("control: the untouched copy passes")
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
            results = list(ex.map(lambda im: run_one(work, im[0], im[1]), enumerate(MUTANTS, 1)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    caught = 0
    for (name, rel, _, _), (hit, evidence) in zip(MUTANTS, results):
        caught += hit is True
        print("  %-8s %-50s %s" % ({True: "caught", False: "SURVIVED", None: "BROKEN"}[hit], name, evidence))
    print("MUTANTS: %d of %d caught" % (caught, len(MUTANTS)))
    return 0 if caught == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
