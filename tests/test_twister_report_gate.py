"""Synthetic regression examples for suite-level versus case-level release gates.

These are deliberately simplified JUnit fixtures, not outputs from a real
Twister invocation. The required case list is independent of either report.
"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from hil_attest.cli import main


class TwisterReportGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.artifact = self.root / "zephyr.elf"
        self.artifact.write_bytes(b"synthetic firmware, not a real ELF")
        self.dut = self.root / "dut.json"
        self.dut.write_text(json.dumps({"board": "qemu_x86_64", "target": "x86_64"}))
        self.requirements = ["--require-passed-test", "radio::boot",
                             "--require-passed-test", "radio::reconnect"]

    def create(self, report_name, xml):
        report = self.root / report_name
        report.write_text(xml, encoding="utf-8")
        statement = self.root / (report_name + ".json")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["create", "--artifact", str(self.artifact),
                                   "--junit", str(report), "--dut", str(self.dut),
                                   "--output", str(statement)]), 0)
        return statement, report

    def verify(self, statement, report, *policy):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return main(["verify", str(statement), "--artifact", str(self.artifact),
                         "--junit", str(report), "--dut", str(self.dut), *policy])

    def test_case_level_report_requires_executed_pass(self):
        att, report = self.create("twister_report.xml", """
        <testsuites><testsuite name="radio">
          <testcase classname="radio" name="boot"/>
          <testcase classname="radio" name="reconnect"><skipped/></testcase>
        </testsuite></testsuites>""")
        predicate = json.loads(att.read_text())["predicate"]
        self.assertEqual(predicate["result"], "WARNED")
        self.assertEqual(self.verify(att, report, *self.requirements), 1)

    def test_suite_only_cannot_satisfy_independent_case_policy(self):
        att, report = self.create("twister.xml", """
        <testsuites><testsuite name="radio">
          <testcase name="radio"/>
        </testsuite></testsuites>""")
        self.assertEqual(json.loads(att.read_text())["predicate"]["result"], "PASSED")
        self.assertEqual(self.verify(att, report, "--require-result", "PASSED",
                                     *self.requirements), 1)

    def test_all_independently_required_cases_pass(self):
        att, report = self.create("twister_report.xml", """
        <testsuites><testsuite name="radio">
          <testcase classname="radio" name="boot"/>
          <testcase classname="radio" name="reconnect"/>
        </testsuite></testsuites>""")
        self.assertEqual(self.verify(att, report, "--require-result", "PASSED",
                                     *self.requirements), 0)


if __name__ == "__main__":
    unittest.main()
