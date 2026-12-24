#!/usr/bin/env python3
"""Preflight: judge every item of a batch against the rules BEFORE anything leaves. Sends nothing, no network.

  preflight.py --batch drafts/batch.json [--rules rules] [--json]

Each draft gets PASS or FAIL; every failure names the rule it breaks and how to fix it.
Exit codes: 0 all PASS · 1 at least one FAIL · 2 checks.json is out of date with rules.md (or unreadable input)
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harnesslib as H  # noqa: E402

PLACEHOLDER_RE = re.compile(r"\{[^{}\n]*\}|\[\[|\]\]|\[[A-Z_ ]{2,30}\]|<[A-Za-z_][^<>\n]{1,40}>|\bTODO\b|\bTBD\b|\bXXX+\b|lorem ipsum", re.I)
ADDRESS_RE = re.compile(r"^[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)$")
FIXES = {
    "EMPTY": "Write the message, then run preflight again. Until then it does not leave.",
    "PLACEHOLDER": "Fill in or delete the unfilled placeholder.",
    "TOO_SHORT": "Add the concrete detail the reader needs (what, when, what to do).",
    "TOO_LONG": "Cut it down: one fact, one consequence, one action.",
    "FOOTER": "End the message with the required footer, verbatim.",
    "SUBJECT": "Shorten the subject and drop any fake 'Re:' / 'Fwd:' prefix.",
    "RECIPIENT": "Fix the address, or move the recipient out of this batch.",
    "DOMAIN": "This domain is not on the allowlist: remove the draft or get the allowlist changed (human-approved).",
    "DUPLICATE_RECIPIENT": "Keep a single draft per recipient in a batch.",
    "WRONG_NAME": "Address the message to this recipient's own name, exactly as on record.",
    "OTHER_NAME": "This text names a different recipient of the same batch: rebuild it from the right record.",
    "VOLUME": "Split the batch, or get the cap changed in the rules (human-approved).",
}


def words(text):
    return len(text.split())


def run(batch, checks):
    """Return {"verdict", "pass", "fail", "batch_failures", "results": [{"id", "to", "verdict", "failures"}]}."""
    pf = checks.get("preflight", {})
    ids = pf.get("rule_ids", {})
    drafts = batch.get("drafts", [])

    def fail(code, detail):
        return {"code": code, "rule": ids.get(code, ""), "detail": detail, "fix": FIXES.get(code, "")}

    batch_failures = []
    cap = pf.get("max_batch")
    if cap is not None and len(drafts) > cap:
        batch_failures.append(fail("VOLUME", "%d drafts, the cap is %d per batch" % (len(drafts), cap)))

    names = [d.get("name", "").strip() for d in drafts]
    seen, results = {}, []
    for d in drafts:
        fs = []
        body, subject, to, name = d.get("body", ""), d.get("subject", ""), d.get("to", "").strip(), d.get("name", "").strip()
        if not body.strip():
            fs.append(fail("EMPTY", "no body"))
        else:
            m = PLACEHOLDER_RE.search(subject + "\n" + body)
            if m:
                fs.append(fail("PLACEHOLDER", "unfilled placeholder '%s'" % m.group(0)))
            n = words(body)
            if pf.get("min_words") and n < pf["min_words"]:
                fs.append(fail("TOO_SHORT", "%d words, minimum %d" % (n, pf["min_words"])))
            if pf.get("max_words") and n > pf["max_words"]:
                fs.append(fail("TOO_LONG", "%d words, maximum %d" % (n, pf["max_words"])))
            footer = pf.get("footer")
            if footer and not body.rstrip().endswith(footer):
                fs.append(fail("FOOTER", "does not end with the required footer"))
            if name and name not in body:
                fs.append(fail("WRONG_NAME", "the body never names '%s'" % name))
            for other in names:
                if other and other != name and other in body:
                    fs.append(fail("OTHER_NAME", "the body names '%s', another recipient of this batch" % other))
                    break
        if not subject.strip() or len(subject) > pf.get("max_subject", 10 ** 6) or re.match(r"\s*(re|fwd?)\s*:", subject, re.I):
            fs.append(fail("SUBJECT", "subject is empty, longer than %s characters, or starts with Re:/Fwd:" % pf.get("max_subject", "the limit")))
        m = ADDRESS_RE.match(to)
        if not m:
            fs.append(fail("RECIPIENT", "'%s' is not a valid address" % to))
        else:
            allowed = pf.get("allowed_domains")
            dom = m.group(1).lower()
            if allowed and not any(dom == x or dom.endswith("." + x) for x in allowed):
                fs.append(fail("DOMAIN", "'%s' is not an allowed recipient domain" % m.group(1)))
            if to.lower() in seen:
                fs.append(fail("DUPLICATE_RECIPIENT", "same recipient as draft %s" % seen[to.lower()]))
            seen.setdefault(to.lower(), d.get("id"))
        for f in H.scan_text(subject + "\n" + body, checks.get("line_rules", []), outbound_only=True):
            if f["severity"] == "ERROR":
                fs.append({"code": "RULE", "rule": f["rule"], "detail": "%s: '%s'" % (f["message"], f["match"]), "fix": f["fix"]})
        results.append({"id": d.get("id"), "to": to, "verdict": "FAIL" if fs else "PASS", "failures": fs})

    nfail = sum(r["verdict"] == "FAIL" for r in results)
    return {"verdict": "FAIL" if (nfail or batch_failures or not drafts) else "PASS", "pass": len(results) - nfail, "fail": nfail,
            "batch_failures": batch_failures, "results": results}


def render(report):
    lines = []
    for f in report["batch_failures"]:
        lines.append("  ✗ BATCH  %s [%s] %s  → %s" % (f["code"], f["rule"], f["detail"], f["fix"]))
    for r in report["results"]:
        lines.append("  %s %s  %s" % ("✓" if r["verdict"] == "PASS" else "✗", r["id"], r["to"]))
        for f in r["failures"]:
            lines.append("      %s [%s] %s  → %s" % (f["code"], f["rule"], f["detail"], f["fix"]))
    lines.append("PREFLIGHT %s: %d PASS, %d FAIL%s" % (report["verdict"], report["pass"], report["fail"],
                                                      ", %d batch-level failure(s)" % len(report["batch_failures"]) if report["batch_failures"] else ""))
    return "\n".join(lines)


def load_and_run(batch_path, rules_dir):
    checks = H.load_checks(rules_dir)
    batch = json.loads(H.read(batch_path))
    return batch, run(batch, checks)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--rules", default="rules")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        _, report = load_and_run(a.batch, a.rules)
    except (H.StaleChecks, OSError, ValueError) as e:
        print("STALE: %s" % e, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False) if a.json else render(report))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
