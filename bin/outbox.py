#!/usr/bin/env python3
"""Human-in-the-loop gate for an irreversible, outward-facing action. The harness prepares and stops; a person approves.

  outbox.py prepare --batch drafts/batch.json [--rules rules] [--out outbox]
        runs preflight; only a fully passing batch is frozen into outbox/<batch_id>/ with its SHA-256
  outbox.py approve outbox/<batch_id> --by NAME --confirm HASH8 [--rules rules]
        NAME must be listed in rules/APPROVERS; HASH8 is the first 8 hex digits shown by 'prepare'
  outbox.py send outbox/<batch_id> [--rules rules] [--sender-cmd "command"]
        refuses unless: approved, the batch is byte-identical to what was approved, the rules version is the one
        it was approved under, preflight still passes, and it was not sent before.
        Default sender is a dry run that only writes outbox/<batch_id>/sent.log. This repo ships no network code.

Exit codes: 0 done · 1 refused · 2 unusable input
"""
import argparse
import datetime
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harnesslib as H  # noqa: E402
import preflight  # noqa: E402


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def load_manifest(d):
    return json.loads(H.read(os.path.join(d, "manifest.json")))


def save_manifest(d, m):
    tmp = os.path.join(d, ".manifest.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, os.path.join(d, "manifest.json"))


def refuse(msg):
    print("REFUSED: " + msg)
    return 1


def cmd_prepare(a):
    batch, report = preflight.load_and_run(a.batch, a.rules)
    print(preflight.render(report))
    if report["verdict"] != "PASS":
        return refuse("preflight did not pass; nothing was queued. Fix the drafts and prepare again.")
    bid = str(batch.get("batch_id", ""))
    if not bid or not bid.replace("-", "").replace("_", "").isalnum():
        return refuse("batch_id must be letters, digits, dash or underscore")
    d = os.path.join(a.out, bid)
    if os.path.exists(d):
        return refuse("%s already exists; a prepared batch is never overwritten (use a new batch_id)" % d)
    os.makedirs(d)
    shutil.copyfile(a.batch, os.path.join(d, "batch.json"))
    digest = sha256(os.path.join(d, "batch.json"))
    save_manifest(d, {"batch_id": bid, "state": "awaiting_approval", "sha256": digest, "items": len(batch["drafts"]),
                      "rules_version": H.version(a.rules)[1], "prepared_at": now(), "approval": None, "sent_at": None})
    print("PREPARED %s: %d item(s), rules %s, sha256 %s" % (d, len(batch["drafts"]), H.version(a.rules)[1] or "unversioned", digest))
    print("STOP. A person reviews %s/batch.json and then runs:" % d)
    print("  outbox.py approve %s --by <name> --confirm %s" % (d, digest[:8]))
    return 0


def cmd_approve(a):
    m = load_manifest(a.dir)
    if m["state"] != "awaiting_approval":
        return refuse("batch is '%s', not awaiting approval" % m["state"])
    approvers = [x.strip() for x in H.read(os.path.join(a.rules, "APPROVERS")).splitlines() if x.strip() and not x.startswith("#")]
    if a.by not in approvers:
        return refuse("'%s' is not listed in %s/APPROVERS" % (a.by, a.rules))
    digest = sha256(os.path.join(a.dir, "batch.json"))
    if digest != m["sha256"]:
        return refuse("batch.json changed since it was prepared; prepare it again under a new batch_id")
    if a.confirm != digest[:8]:
        return refuse("--confirm does not match this batch (expected the 8 hex digits printed by 'prepare')")
    m["state"] = "approved"
    m["approval"] = {"by": a.by, "at": now(), "sha256": digest, "rules_version": H.version(a.rules)[1]}
    save_manifest(a.dir, m)
    print("APPROVED %s by %s (sha256 %s, rules %s)" % (a.dir, a.by, digest[:8], m["approval"]["rules_version"] or "unversioned"))
    return 0


def cmd_send(a):
    m = load_manifest(a.dir)
    if m["state"] == "sent":
        return refuse("this batch was already sent at %s; it is never sent twice" % m["sent_at"])
    if m["state"] != "approved" or not m.get("approval"):
        return refuse("no human approval on record for this batch")
    path = os.path.join(a.dir, "batch.json")
    if sha256(path) != m["approval"]["sha256"]:
        return refuse("batch.json is not what was approved (content changed after approval)")
    current = H.version(a.rules)[1]
    if current != m["approval"]["rules_version"]:
        return refuse("rules changed since approval (%s → %s): prepare and approve again" % (m["approval"]["rules_version"], current))
    batch, report = preflight.load_and_run(path, a.rules)
    if report["verdict"] != "PASS":
        print(preflight.render(report))
        return refuse("preflight no longer passes")
    log = os.path.join(a.dir, "sent.log")
    with open(log, "a", encoding="utf-8") as f:
        for d in batch["drafts"]:
            if a.sender_cmd:
                r = subprocess.run(shlex.split(a.sender_cmd), input=json.dumps(d), text=True, capture_output=True)
                if r.returncode != 0:
                    f.write("%s FAILED %s → %s (exit %d)\n" % (now(), d["id"], d["to"], r.returncode))
                    m["state"] = "partially_sent"
                    save_manifest(a.dir, m)
                    return refuse("sender failed on %s; stopped. State is 'partially_sent': a person decides what happens next." % d["id"])
                f.write("%s SENT %s → %s\n" % (now(), d["id"], d["to"]))
            else:
                f.write("%s DRY-RUN would deliver %s → %s\n" % (now(), d["id"], d["to"]))
    m["state"], m["sent_at"] = "sent", now()
    save_manifest(a.dir, m)
    print("%s %d item(s); log: %s" % ("SENT" if a.sender_cmd else "DRY-RUN complete:", len(batch["drafts"]), log))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--batch", required=True)
    p.add_argument("--rules", default="rules")
    p.add_argument("--out", default="outbox")
    p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser("approve")
    p.add_argument("dir")
    p.add_argument("--by", required=True)
    p.add_argument("--confirm", required=True)
    p.add_argument("--rules", default="rules")
    p.set_defaults(fn=cmd_approve)
    p = sub.add_parser("send")
    p.add_argument("dir")
    p.add_argument("--rules", default="rules")
    p.add_argument("--sender-cmd")
    p.set_defaults(fn=cmd_send)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (H.StaleChecks, OSError, ValueError, KeyError) as e:
        print("UNUSABLE: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
