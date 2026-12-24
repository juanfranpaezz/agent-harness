"""Shared helpers: parse the rules directory and apply machine-checkable rules. Python 3 stdlib only."""
import fnmatch
import json
import os
import re

RULE_RE = re.compile(r"^- \*\*([A-Z]{2,5}-\d+)\*\*\s*(.*)$")
ID_RE = re.compile(r"\b([A-Z]{2,5})-(\d+)\b")
VERSION_RE = re.compile(r"^v(\d+) · (\d{4}-\d{2}-\d{2})$")
WAIVER = "check-ok"  # a line carrying this marker was reviewed by a person and is skipped by the scanner


class StaleChecks(Exception):
    """checks.json cites a rule that rules.md does not define (or has retired)."""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def load_rules(rules_dir):
    """Return ({rule_id: {"text", "retired", "line"}}, [duplicate ids])."""
    rules, dupes = {}, []
    for n, line in enumerate(read(os.path.join(rules_dir, "rules.md")).splitlines(), 1):
        m = RULE_RE.match(line)
        if not m:
            continue
        rid, text = m.group(1), m.group(2).strip()
        if rid in rules:
            dupes.append(rid)
        rules[rid] = {"text": text, "retired": text.startswith("~~") or "RETIRED" in text, "line": n}
    return rules, dupes


def version(rules_dir):
    """Return (N, 'vN · date') or (0, '') when nothing has been sealed yet."""
    p = os.path.join(rules_dir, "VERSION")
    if not os.path.exists(p):
        return 0, ""
    line = read(p).splitlines()[0].strip() if read(p).strip() else ""
    m = VERSION_RE.match(line)
    return (int(m.group(1)), line) if m else (-1, line)


def load_checks(rules_dir):
    """Load checks.json and refuse to run if it cites rules that are missing or retired."""
    p = os.path.join(rules_dir, "checks.json")
    if not os.path.exists(p):
        return {"stages": [], "line_rules": [], "preflight": {}}
    try:
        checks = json.loads(read(p))
    except ValueError as e:
        raise StaleChecks("checks.json is not valid JSON: %s" % e)
    rules, _ = load_rules(rules_dir)
    cited = [r.get("id", "") for r in checks.get("line_rules", [])]
    cited += list(checks.get("preflight", {}).get("rule_ids", {}).values())
    problems = []
    for rid in sorted(set(cited)):
        if rid not in rules:
            problems.append("%s is not defined in rules.md" % (rid or "(empty id)"))
        elif rules[rid]["retired"]:
            problems.append("%s is retired in rules.md" % rid)
    for r in checks.get("line_rules", []):
        try:
            re.compile(r.get("pattern", ""))
        except re.error as e:
            problems.append("%s: bad pattern (%s)" % (r.get("id"), e))
    if problems:
        raise StaleChecks("checks.json is out of date with rules.md: " + "; ".join(problems))
    return checks


def _flags(rule):
    return re.I if "i" in rule.get("flags", "") else 0


def applies(rule, path):
    globs = rule.get("applies_to")
    if not globs:
        return True
    p = path.replace(os.sep, "/")
    return any(fnmatch.fnmatch(p, g) or fnmatch.fnmatch(os.path.basename(p), g) for g in globs)


def scan_text(text, line_rules, path="", outbound_only=False):
    """Apply line rules to text. Returns [{rule, severity, line, match, message, fix, path}]."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if WAIVER in line:
            continue
        for r in line_rules:
            if outbound_only and not r.get("outbound"):
                continue
            if not outbound_only and not applies(r, path):
                continue
            m = re.search(r["pattern"], line, _flags(r))
            if m:
                out.append({"rule": r["id"], "severity": r.get("severity", "ERROR"), "line": n, "match": m.group(0),
                            "message": r.get("message", ""), "fix": r.get("fix", ""), "path": path})
    return out
