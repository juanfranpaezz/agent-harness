"""Tests for check.py, preflight.py, outbox.py and wave.py through their command lines. Stdlib only, no network."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin")


def run(tool, *args, cwd=None):
    p = subprocess.run([sys.executable, os.path.join(BIN, tool)] + list(args), cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class Case(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        for name in ("rules", "drafts", "deliverables"):
            shutil.copytree(os.path.join(ROOT, "example", name), os.path.join(self.d, name))

    def path(self, *parts):
        return os.path.join(self.d, *parts)

    def edit(self, rel, old, new):
        with open(self.path(rel), encoding="utf-8") as f:
            s = f.read()
        self.assertIn(old, s)
        with open(self.path(rel), "w", encoding="utf-8") as f:
            f.write(s.replace(old, new))

    def append(self, rel, text):
        with open(self.path(rel), "a", encoding="utf-8") as f:
            f.write(text)

    def seal(self, n=1, date="2026-01-15"):
        """Do by hand what bump-version.sh does, so these tests do not need git."""
        stamp = "v%d · %s" % (n, date)
        with open(self.path("rules", "VERSION"), "w", encoding="utf-8") as f:
            f.write(stamp + "\n")
        for rel in ("rules/rules.md", "rules/AGENTS.md"):
            with open(self.path(rel), encoding="utf-8") as f:
                lines = f.read().split("\n")
            lines[0] = stamp
            with open(self.path(rel), "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        with open(self.path("rules/flow.mmd"), encoding="utf-8") as f:
            s = f.read().split("\n")
        s = [("%% rules " + stamp) if l.startswith("%% rules v") else l for l in s]
        with open(self.path("rules/flow.mmd"), "w", encoding="utf-8") as f:
            f.write("\n".join(s))
        entries = "".join("## %s · v%d · change %d\n- Why: test\n\n" % (date, k, k) for k in range(n, 0, -1))
        with open(self.path("rules/CHANGELOG.md"), "w", encoding="utf-8") as f:
            f.write("# Changelog · newest first\n\n" + entries)


class CheckRules(Case):
    def check(self):
        return run("check.py", "rules", "rules", cwd=self.d)

    def test_seed_is_clean_and_says_it_is_unversioned(self):
        rc, out = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn("not versioned yet", out)

    def test_sealed_rules_are_clean(self):
        self.seal(3)
        rc, out = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn("rules OK: v3", out)

    def test_dangling_reference(self):
        self.append("rules/AGENTS.md", "\n14. See VOL-9.\n")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("AGENTS.md cites VOL-9, which rules.md does not define", out)   # the finding, not a crash that names the ID

    def test_unknown_prefix_is_not_a_reference(self):
        self.append("rules/AGENTS.md", "\n14. Files are UTF-8 and hashed with SHA-256.\n")
        self.assertEqual(self.check()[0], 0)

    def test_duplicate_rule_id(self):
        self.append("rules/rules.md", "\n- **VOL-1** A second, different cap.\n")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("VOL-1 more than once", out)

    def test_copied_rule_text(self):
        self.append("rules/AGENTS.md", "\n14. Agents never promise refunds, credits, discounts or prices.\n")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("copies the text of MNY-1", out)

    def test_citing_a_retired_rule_is_a_warning(self):
        self.append("rules/AGENTS.md", "\n14. See MSG-7.\n")
        rc, out = self.check()
        self.assertEqual(rc, 0)
        self.assertIn("MSG-7, which is retired", out)

    def test_checks_citing_a_missing_rule_is_stale(self):
        self.edit("rules/checks.json", '"VOLUME": "VOL-1"', '"VOLUME": "VOL-99"')
        rc, out = self.check()
        self.assertEqual(rc, 2)
        self.assertIn("VOL-99 is not defined", out)

    def test_checks_citing_a_retired_rule_is_stale(self):
        self.edit("rules/checks.json", '"FOOTER": "MSG-1"', '"FOOTER": "MSG-7"')
        rc, out = self.check()
        self.assertEqual(rc, 2)
        self.assertIn("MSG-7 is retired", out)

    def test_backup_copy_in_rules_dir(self):
        shutil.copy(self.path("rules/rules.md"), self.path("rules/rules.md.bak-old"))
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("backup or dated copy", out)

    def test_stage_outside_the_closed_list(self):
        self.edit("rules/flow.mmd", 'sent(["sent"])', 'sent(["delivered"])')
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("stage node 'delivered'", out)

    def test_stamp_mismatch(self):
        self.seal(2)
        self.edit("rules/flow.mmd", "%% rules v2", "%% rules v1")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("diagram stamp", out)

    def test_changelog_duplicate_and_wrong_top(self):
        self.seal(2)
        self.append("rules/CHANGELOG.md", "## 2026-01-01 · v1 · again\n")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("repeats a version", out)
        self.seal(2)
        self.edit("rules/VERSION", "v2", "v3")
        self.assertIn("first CHANGELOG.md entry is not v3", self.check()[1])

    def test_missing_required_file(self):
        os.remove(self.path("rules/WRITER"))
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("WRITER", out)


class Scan(Case):
    def test_finds_error_and_warning_and_honours_the_waiver(self):
        rc, out = run("check.py", "scan", "--json", "deliverables", cwd=self.d)
        self.assertEqual(rc, 1)
        found = json.loads(out)["findings"]
        self.assertEqual(sorted((f["rule"], f["severity"], f["line"]) for f in found),
                         [("ACT-2", "WARNING", 5), ("MNY-1", "ERROR", 4)])  # line 6 has 'credit' but is waived

    def test_clean_file_passes_and_warnings_do_not_fail(self):
        with open(self.path("deliverables/builder-notes.md"), "w", encoding="utf-8") as f:
            f.write("All good.\nMaybe the bot answers customers one day.\n")
        rc, out = run("check.py", "scan", "deliverables", cwd=self.d)
        self.assertEqual(rc, 0, out)
        self.assertIn("0 error(s), 1 warning(s)", out)

    def test_applies_to_limits_a_rule_to_matching_files(self):
        for name in ("notes.md", "welcome.msg.md"):
            with open(self.path("deliverables", name), "w", encoding="utf-8") as f:
                f.write("We will leverage the backend.\n")
        rc, out = run("check.py", "scan", "--json", "deliverables/notes.md", "deliverables/welcome.msg.md", cwd=self.d)
        paths = [f["path"] for f in json.loads(out)["findings"]]
        self.assertEqual(paths, ["deliverables/welcome.msg.md"])

    def test_stale_checks_stop_the_scan(self):
        self.edit("rules/checks.json", '"id": "MNY-1"', '"id": "MNY-9"')
        self.assertEqual(run("check.py", "scan", "deliverables", cwd=self.d)[0], 2)

    def test_missing_path_is_not_a_silent_pass(self):
        self.assertEqual(run("check.py", "scan", "no-such-folder", cwd=self.d)[0], 2)


class Preflight(Case):
    def pf(self, batch):
        rc, out = run("preflight.py", "--batch", batch, "--json", cwd=self.d)
        return rc, (json.loads(out) if rc in (0, 1) else out)

    def write_batch(self, drafts, name="drafts/t.json", bid="t-1"):
        with open(self.path(name), "w", encoding="utf-8") as f:
            json.dump({"batch_id": bid, "drafts": drafts}, f)
        return name

    def good(self):
        with open(self.path("drafts/batch-good.json"), encoding="utf-8") as f:
            return json.load(f)["drafts"]

    def test_good_batch_passes(self):
        rc, rep = self.pf("drafts/batch-good.json")
        self.assertEqual((rc, rep["pass"], rep["fail"]), (0, 3, 0))

    def test_bad_batch_names_every_broken_rule(self):
        rc, rep = self.pf("drafts/batch-bad.json")
        self.assertEqual((rc, rep["pass"], rep["fail"]), (1, 1, 4))
        got = {r["id"]: sorted((f["code"], f["rule"]) for f in r["failures"]) for r in rep["results"]}
        self.assertEqual(got["n-001"], [])
        self.assertEqual(got["n-102"], [("OTHER_NAME", "MSG-5"), ("SUBJECT", "MSG-6"), ("WRONG_NAME", "MSG-5")])
        self.assertEqual(got["n-103"], [("FOOTER", "MSG-1"), ("PLACEHOLDER", "MSG-4"), ("RULE", "MNY-1"), ("RULE", "MSG-2"), ("TOO_SHORT", "MSG-3")])
        self.assertEqual(got["n-104"], [("DUPLICATE_RECIPIENT", "VOL-2")])
        self.assertEqual(got["n-105"], [("DOMAIN", "VOL-3")])

    def test_every_failure_has_a_fix(self):
        _, rep = self.pf("drafts/batch-bad.json")
        for r in rep["results"]:
            for f in r["failures"]:
                self.assertTrue(f["fix"], f)

    def test_volume_cap_fails_the_whole_batch(self):
        base = self.good()[0]
        drafts = [dict(base, id="v-%d" % i, to="c%d@example.com" % i) for i in range(21)]
        rc, rep = self.pf(self.write_batch(drafts))
        self.assertEqual(rc, 1)
        self.assertEqual(rep["fail"], 0)
        self.assertEqual([f["code"] for f in rep["batch_failures"]], ["VOLUME"])
        rc, rep = self.pf(self.write_batch(drafts[:20]))
        self.assertEqual(rc, 0)

    def test_too_long_empty_and_bad_address(self):
        g = self.good()[0]
        long_body = g["body"].replace("Thank you", "word " * 120 + "Thank you")
        rc, rep = self.pf(self.write_batch([dict(g, body=long_body), dict(g, id="e", to="b@example.com", body=" "),
                                            dict(g, id="a", to="not-an-address")]))
        codes = [[f["code"] for f in r["failures"]] for r in rep["results"]]
        self.assertEqual(codes, [["TOO_LONG"], ["EMPTY"], ["RECIPIENT"]])

    def test_empty_batch_is_not_a_pass(self):
        self.assertEqual(self.pf(self.write_batch([]))[0], 1)

    def test_lookalike_domain_is_rejected(self):
        self.edit("rules/checks.json", '"allowed_domains": ["example.com", "example.org"]', '"allowed_domains": ["corp.test"]')
        g = self.good()[0]
        rc, rep = self.pf(self.write_batch([dict(g, to="owner@evilcorp.test"), dict(g, id="s", to="owner@mail.corp.test")]))
        self.assertEqual([[f["code"] for f in r["failures"]] for r in rep["results"]], [["DOMAIN"], []])

    def test_stale_checks_stop_preflight(self):
        self.edit("rules/checks.json", '"FOOTER": "MSG-1"', '"FOOTER": "MSG-7"')
        self.assertEqual(self.pf("drafts/batch-good.json")[0], 2)


class Outbox(Case):
    def setUp(self):
        super().setUp()
        self.seal(1)
        self.dir = "outbox/notices-001"

    def ob(self, *args):
        return run("outbox.py", *args, cwd=self.d)

    def manifest(self):
        with open(self.path(self.dir, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)

    def prepare(self):
        rc, out = self.ob("prepare", "--batch", "drafts/batch-good.json")
        self.assertEqual(rc, 0, out)
        return self.manifest()["sha256"][:8]

    def approve(self, h8):
        rc, out = self.ob("approve", self.dir, "--by", "maintainer", "--confirm", h8)
        self.assertEqual(rc, 0, out)

    def test_bad_batch_is_never_queued(self):
        rc, out = self.ob("prepare", "--batch", "drafts/batch-bad.json")
        self.assertEqual(rc, 1)
        self.assertFalse(os.path.exists(self.path("outbox")))

    def test_happy_path_sends_once(self):
        h8 = self.prepare()
        self.assertEqual(self.manifest()["state"], "awaiting_approval")
        self.approve(h8)
        rc, out = self.ob("send", self.dir)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.manifest()["state"], "sent")
        with open(self.path(self.dir, "sent.log"), encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 3)
        rc, out = self.ob("send", self.dir)
        self.assertEqual(rc, 1)
        self.assertIn("never sent twice", out)

    def test_send_without_approval_is_refused(self):
        self.prepare()
        rc, out = self.ob("send", self.dir)
        self.assertEqual(rc, 1)
        self.assertIn("no human approval", out)
        self.assertFalse(os.path.exists(self.path(self.dir, "sent.log")))

    def test_approver_must_be_listed_and_confirm_must_match(self):
        h8 = self.prepare()
        self.assertIn("not listed", self.ob("approve", self.dir, "--by", "builder-a", "--confirm", h8)[1])
        self.assertIn("--confirm does not match", self.ob("approve", self.dir, "--by", "maintainer", "--confirm", "00000000")[1])
        self.assertEqual(self.manifest()["state"], "awaiting_approval")

    def test_edit_between_prepare_and_approve_is_refused(self):
        h8 = self.prepare()
        self.edit(self.dir + "/batch.json", "6:00 to 7:00", "6:00 to 9:00")
        rc, out = self.ob("approve", self.dir, "--by", "maintainer", "--confirm", h8)
        self.assertEqual(rc, 1)
        self.assertIn("changed since it was prepared", out)

    def test_edit_after_approval_is_refused(self):
        self.approve(self.prepare())
        self.edit(self.dir + "/batch.json", "6:00 to 7:00", "6:00 to 9:00")
        rc, out = self.ob("send", self.dir)
        self.assertEqual(rc, 1)
        self.assertIn("not what was approved", out)
        self.assertFalse(os.path.exists(self.path(self.dir, "sent.log")))

    def test_rules_change_voids_the_approval(self):
        self.approve(self.prepare())
        self.seal(2)
        rc, out = self.ob("send", self.dir)
        self.assertEqual(rc, 1)
        self.assertIn("rules changed since approval", out)

    def test_prepared_batch_is_never_overwritten(self):
        self.prepare()
        rc, out = self.ob("prepare", "--batch", "drafts/batch-good.json")
        self.assertEqual(rc, 1)
        self.assertIn("never overwritten", out)

    def test_sender_command_gets_each_item_and_a_failure_stops_the_batch(self):
        self.approve(self.prepare())
        rc, out = self.ob("send", self.dir, "--sender-cmd", "%s -c 'import sys; sys.exit(3)'" % sys.executable)
        self.assertEqual(rc, 1)
        self.assertEqual(self.manifest()["state"], "partially_sent")
        with open(self.path(self.dir, "sent.log"), encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 1)  # stopped at the first failure
        self.assertEqual(self.ob("send", self.dir)[0], 1)  # and it does not resume by itself

    def test_sender_command_success(self):
        self.approve(self.prepare())
        sink = self.path("sink.txt")
        cmd = "%s -c \"import sys,json; open(r'%s','a').write(json.load(sys.stdin)['to']+'\\n')\"" % (sys.executable, sink)
        rc, out = self.ob("send", self.dir, "--sender-cmd", cmd)
        self.assertEqual(rc, 0, out)
        with open(sink, encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 3)


class Wave(Case):
    def setUp(self):
        super().setUp()
        self.seal(2)

    def wv(self, *args):
        return run("wave.py", *args, cwd=self.d)

    def report(self, session, name, text):
        with open(self.path("waves/w1", session, name), "w", encoding="utf-8") as f:
            f.write(text)

    def new(self):
        rc, out = self.wv("new", "waves/w1", "--builders", "alpha,beta")
        self.assertEqual(rc, 0, out)

    def fill_all(self):
        for b in ("alpha", "beta"):
            self.report(b, "REPORT.md", "Read rules v2, commit abc\n\nwork\n\nSTATUS: DONE\n")
        self.report("verifier", "VERIFICATION.md", "Read rules v2, commit abc\n\n| alpha | APPLY |\n| beta | DO NOT APPLY |\n\nSTATUS: DONE\n")
        self.report("consolidator", "SUMMARY.md", "Read rules v2, commit abc\n\nsummary\n\nSTATUS: DONE\n")

    def test_new_needs_a_sealed_version(self):
        os.remove(self.path("rules/VERSION"))
        rc, out = self.wv("new", "waves/w1", "--builders", "alpha")
        self.assertEqual(rc, 1)
        self.assertIn("bump first", out)

    def test_new_scaffolds_briefs_pinned_to_the_version(self):
        self.new()
        with open(self.path("waves/w1/alpha/BRIEF.md"), encoding="utf-8") as f:
            brief = f.read()
        self.assertIn("builder `alpha`", brief)
        self.assertIn("rules v2", brief)
        self.assertNotIn("{{", brief)
        for s in ("beta", "verifier", "consolidator"):
            self.assertTrue(os.path.exists(self.path("waves/w1", s, "BRIEF.md")))
        self.assertEqual(self.wv("new", "waves/w1", "--builders", "alpha")[0], 1)  # never overwrites a wave

    def test_bad_builder_names(self):
        for bad in ("../x", "verifier", "Has Space"):
            self.assertEqual(self.wv("new", "waves/w2", "--builders", bad)[0], 1, bad)

    def test_complete_wave(self):
        self.new()
        self.fill_all()
        rc, out = self.wv("status", "waves/w1")
        self.assertEqual(rc, 0, out)
        self.assertIn("WAVE COMPLETE", out)

    def test_each_way_a_wave_is_not_complete(self):
        cases = [
            ("beta", "REPORT.md", None, "NO DELIVERY"),
            ("beta", "REPORT.md", "Read rules v2\n\nstill working\n", "NO STATUS"),
            ("beta", "REPORT.md", "Read rules v2\n\nSTATUS: HARD_STOP no access to the input file\n", "HARD_STOP"),
            ("beta", "REPORT.md", "Read rules v1, commit abc\n\nSTATUS: DONE\n", "STALE RULES"),
            ("beta", "REPORT.md", "# Report\n\nSTATUS: DONE\n", "NO RULES LINE"),
            ("verifier", "VERIFICATION.md", "Read rules v2\n\n| alpha | APPLY |\n\nSTATUS: DONE\n", "INCOMPLETE"),
        ]
        self.new()
        for session, name, text, expected in cases:
            self.fill_all()
            if text is None:
                os.remove(self.path("waves/w1", session, name))
            else:
                self.report(session, name, text)
            rc, out = self.wv("status", "waves/w1")
            self.assertEqual(rc, 1, expected)
            self.assertIn(expected, out)
            self.assertIn("WAVE NOT COMPLETE", out)


if __name__ == "__main__":
    unittest.main()
