#!/usr/bin/env python3
"""Scaffold and audit a wave: parallel builders → independent verifier → consolidator.

  wave.py new WAVE_DIR --builders a,b,c [--rules rules]
        creates one folder per session with a BRIEF.md built from templates/, pinned to the current rules version
  wave.py status WAVE_DIR [--rules rules]
        checks the delivery protocol mechanically: every session left its report, the report says which rules
        version it read, that version is the current one, and the last line is 'STATUS: DONE' or
        'STATUS: HARD_STOP <reason>'. The verifier's report must cover every builder.

This tool does not launch agents: start each session with whatever agent CLI you use, pointing it at its BRIEF.md.
Exit codes: 0 wave complete · 1 something is missing, stale or stopped
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harnesslib as H  # noqa: E402

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
REPORTS = {"builder": "REPORT.md", "verifier": "VERIFICATION.md", "consolidator": "SUMMARY.md"}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
READ_RE = re.compile(r"Read rules v(\d+)")
STATUS_RE = re.compile(r"^STATUS: (DONE|HARD_STOP .+)$")


def role_of(session):
    return session if session in ("verifier", "consolidator") else "builder"


def cmd_new(a):
    builders = [b.strip() for b in a.builders.split(",") if b.strip()]
    for b in builders:
        if not NAME_RE.match(b) or b in ("verifier", "consolidator"):
            print("ERROR: invalid builder name '%s'" % b, file=sys.stderr)
            return 1
    if os.path.exists(a.wave):
        print("ERROR: %s already exists" % a.wave, file=sys.stderr)
        return 1
    n, vline = H.version(a.rules)
    if n < 1:
        print("ERROR: no sealed rules version in %s/: bump first, then start the wave" % a.rules, file=sys.stderr)
        return 1
    fill = {"{{WAVE}}": os.path.basename(os.path.normpath(a.wave)), "{{RULES_VERSION}}": "v%d" % n,
            "{{RULES_DIR}}": a.rules, "{{BUILDERS}}": ", ".join(builders)}
    os.makedirs(os.path.join(a.wave, "_context"))
    with open(os.path.join(a.wave, "_context", "PINNED"), "w", encoding="utf-8") as f:
        # A pin, not a copy: a copied rules folder goes stale the moment the rules change.
        f.write("rules %s\nbuilders %s\n" % (vline, ",".join(builders)))
    for s in builders + ["verifier", "consolidator"]:
        os.makedirs(os.path.join(a.wave, s))
        text = H.read(os.path.join(TEMPLATES, "BRIEF-%s.md" % role_of(s)))
        for k, v in dict(fill, **{"{{SESSION}}": s}).items():
            text = text.replace(k, v)
        with open(os.path.join(a.wave, s, "BRIEF.md"), "w", encoding="utf-8") as f:
            f.write(text)
    print("wave %s: %d builder(s) + verifier + consolidator, pinned to rules v%d" % (a.wave, len(builders), n))
    print("next: fill in the TASK section of each builder BRIEF.md, then launch one fresh agent session per folder")
    return 0


def judge(wave, session, current):
    """Return (state, note) for one session folder."""
    p = os.path.join(wave, session, REPORTS[role_of(session)])
    if not os.path.exists(p):
        return "NO DELIVERY", "%s is missing" % REPORTS[role_of(session)]
    lines = [l.strip() for l in H.read(p).splitlines() if l.strip()]
    if not lines:
        return "NO DELIVERY", "report is empty"
    m = READ_RE.search("\n".join(lines[:5]))
    last = STATUS_RE.match(lines[-1])
    if not last:
        return "NO STATUS", "last line is not 'STATUS: DONE' or 'STATUS: HARD_STOP <reason>'"
    if last.group(1).startswith("HARD_STOP"):
        return "HARD_STOP", last.group(1)[len("HARD_STOP "):]
    if not m:
        return "NO RULES LINE", "the report does not start by saying which rules version it read"
    if int(m.group(1)) != current:
        return "STALE RULES", "read v%s, current is v%d" % (m.group(1), current)
    return "DONE", "rules v%d" % current


def cmd_status(a):
    current, _ = H.version(a.rules)
    pinned = H.read(os.path.join(a.wave, "_context", "PINNED"))
    builders = [b for b in re.search(r"^builders (.*)$", pinned, re.M).group(1).split(",") if b]
    ok = True
    rows = []
    for s in builders + ["verifier", "consolidator"]:
        state, note = judge(a.wave, s, current)
        if s == "verifier" and state == "DONE":
            text = H.read(os.path.join(a.wave, s, REPORTS["verifier"]))
            uncovered = [b for b in builders if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(b), text)]
            if uncovered:
                state, note = "INCOMPLETE", "no verdict for: " + ", ".join(uncovered)
        ok = ok and state == "DONE"
        rows.append((s, state, note))
    width = max(len(r[0]) for r in rows)
    for s, state, note in rows:
        print("  %s %-*s  %-13s %s" % ("✓" if state == "DONE" else "✗", width, s, state, note))
    print("WAVE %s (rules v%d)" % ("COMPLETE" if ok else "NOT COMPLETE", current))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("wave")
    p.add_argument("--builders", required=True)
    p.add_argument("--rules", default="rules")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("status")
    p.add_argument("wave")
    p.add_argument("--rules", default="rules")
    p.set_defaults(fn=cmd_status)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
