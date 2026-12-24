#!/usr/bin/env python3
"""Consistency checks against the single source of rules. No network, no dependencies.

  check.py rules [RULES_DIR]            structural check of the rules directory (the bump runs this before sealing)
  check.py scan [--rules DIR] [--json] PATH...   scan work products against the machine-checkable rules

Exit codes: 0 clean (warnings allowed) · 1 at least one ERROR · 2 checks.json is out of date with rules.md
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harnesslib as H  # noqa: E402

REQUIRED = ["rules.md", "AGENTS.md", "WRITER", "APPROVERS", "NEEDS-HUMAN"]
STRAY_RE = re.compile(r"\.bak|\.orig$|~$|\bcopy\b|-v\d+\.|\d{4}-\d{2}-\d{2}", re.I)
STAGE_NODE_RE = re.compile(r'\(\["([^"]*)"\]\)')
CHANGELOG_RE = re.compile(r"^## (\S+) · v(\d+) · (.+)$")
TEXT_EXT = (".md", ".mmd", ".json", ".txt", ".csv")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("**", "").replace("`", "")).strip().lower()


def check_rules(d):
    """Return (errors, warnings, stale) for the rules directory d."""
    err, warn = [], []
    for name in REQUIRED:
        if not os.path.exists(os.path.join(d, name)):
            err.append("missing %s/%s" % (d, name))
    if err:
        return err, warn, False

    files = []
    for root, _, names in os.walk(d):
        for n in sorted(names):
            p = os.path.join(root, n)
            rel = os.path.relpath(p, d)
            if n.startswith(".stamp.") or n.startswith(".write."):
                continue
            files.append((p, rel))
            if STRAY_RE.search(n):
                err.append("%s: backup or dated copy inside the rules directory (one file, one truth; git keeps the history)" % rel)

    rules, dupes = H.load_rules(d)
    for rid in sorted(set(dupes)):
        err.append("rules.md defines %s more than once" % rid)
    if not rules:
        err.append("rules.md defines no rules (expected lines like '- **ABC-1** text')")

    # Version stamps: every stamped artifact says the same version as VERSION.
    n, vline = H.version(d)
    if n == -1:
        err.append("VERSION must be 'vN · YYYY-MM-DD', found '%s'" % vline)
    elif n == 0:
        warn.append("not versioned yet (no VERSION file): stamps and changelog not checked")
    else:
        for p, rel in files:
            first = (H.read(p).splitlines() or [""])[0].strip() if rel.endswith(".md") else ""
            if rel == "rules.md" and first != vline:
                err.append("rules.md line 1 is '%s', VERSION says '%s'" % (first, vline))
            elif rel.endswith(".md") and rel != "CHANGELOG.md" and re.match(r"^v\d+ · ", first) and first != vline:
                err.append("%s line 1 is '%s', VERSION says '%s'" % (rel, first, vline))
            if rel.endswith(".mmd"):
                stamps = re.findall(r"^%% rules (v\d+ · .*)$", H.read(p), re.M)
                if stamps != [vline]:
                    err.append("%s: diagram stamp is %s, VERSION says '%s'" % (rel, stamps or "missing", vline))
        cl = os.path.join(d, "CHANGELOG.md")
        if not os.path.exists(cl):
            err.append("missing CHANGELOG.md")
        else:
            vs = [int(m.group(2)) for m in map(CHANGELOG_RE.match, H.read(cl).splitlines()) if m]
            if len(vs) != len(set(vs)):
                err.append("CHANGELOG.md repeats a version: %s" % sorted(v for v in set(vs) if vs.count(v) > 1))
            if vs != sorted(vs, reverse=True):
                err.append("CHANGELOG.md is not newest-first: %s" % vs)
            if not vs or vs[0] != n:
                err.append("the first CHANGELOG.md entry is not v%d" % n)

    # Dangling references: an ID with a known prefix that rules.md does not define.
    prefixes = {rid.split("-")[0] for rid in rules}
    for p, rel in files:
        if not rel.endswith(TEXT_EXT) or rel in ("CHANGELOG.md", "checks.json"):
            continue
        for m in H.ID_RE.finditer(H.read(p)):
            rid = m.group(0)
            if m.group(1) not in prefixes:
                continue
            if rid not in rules:
                err.append("%s cites %s, which rules.md does not define" % (rel, rid))
            elif rules[rid]["retired"] and rel != "rules.md":
                warn.append("%s cites %s, which is retired" % (rel, rid))

    # Link, don't copy: the text of a rule must live in rules.md only.
    for p, rel in files:
        if not rel.endswith(".md") or rel in ("rules.md", "CHANGELOG.md"):
            continue
        body = norm(H.read(p))
        for rid, r in rules.items():
            text = norm(re.sub(r"\[[^\]]*\]\s*$", "", r["text"]))
            if any(len(part) >= 40 and part in body for part in re.split(r"(?<=[.;:])\s+", text)):
                err.append("%s copies the text of %s: cite the ID instead (a copy goes stale)" % (rel, rid))

    # checks.json must only cite live rules; stage-shaped diagram nodes must use the closed stage list.
    stale = False
    try:
        checks = H.load_checks(d)
    except H.StaleChecks as e:
        err.append(str(e))
        return err, warn, True
    stages = checks.get("stages") or []
    if stages:
        for p, rel in files:
            if not rel.endswith(".mmd"):
                continue
            for label in STAGE_NODE_RE.findall(H.read(p)):
                name = re.split(r"<br\s*/?>", label)[0].strip()
                if name not in stages:
                    err.append("%s: stage node '%s' is not one of the %d stages (%s)" % (rel, name, len(stages), ", ".join(stages)))
    return err, warn, stale


def iter_files(paths):
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs[:] = sorted(x for x in dirs if x not in (".git", "__pycache__", "node_modules"))
                for n in sorted(names):
                    if n.endswith(TEXT_EXT):
                        yield os.path.join(root, n)
        else:
            yield path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rules")
    r.add_argument("dir", nargs="?", default="rules")
    s = sub.add_parser("scan")
    s.add_argument("--rules", default="rules")
    s.add_argument("--json", action="store_true")
    s.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)

    if a.cmd == "rules":
        err, warn, stale = check_rules(a.dir)
        for w in warn:
            print("  ! " + w)
        for e in err:
            print("  ✗ " + e)
        if err:
            print("DO NOT SEAL: %d error(s), %d warning(s)" % (len(err), len(warn)))
            return 2 if stale else 1
        print("rules OK: %s, %d warning(s)" % (H.version(a.dir)[1] or "unversioned", len(warn)))
        return 0

    try:
        checks = H.load_checks(a.rules)
    except H.StaleChecks as e:
        print("STALE: %s" % e, file=sys.stderr)
        return 2
    missing = [p for p in a.paths if not os.path.exists(p)]
    if missing:
        print("STALE: path does not exist: %s" % ", ".join(missing), file=sys.stderr)
        return 2
    findings, nfiles = [], 0
    for p in iter_files(a.paths):
        nfiles += 1
        try:
            findings += H.scan_text(H.read(p), checks.get("line_rules", []), p)
        except UnicodeDecodeError:
            continue
    errors = [f for f in findings if f["severity"] == "ERROR"]
    if a.json:
        print(json.dumps({"rules_version": H.version(a.rules)[1], "files": nfiles, "findings": findings}, indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print("  %s %s:%d  %s  '%s'  %s%s" % ("✗" if f["severity"] == "ERROR" else "!", f["path"], f["line"], f["rule"],
                                                 f["match"], f["message"], ("  → " + f["fix"]) if f["fix"] else ""))
        print("scanned %d file(s) against rules %s: %d error(s), %d warning(s)"
              % (nfiles, H.version(a.rules)[1] or "unversioned", len(errors), len(findings) - len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
