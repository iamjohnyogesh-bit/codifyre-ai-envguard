"""End-to-end tests for the command line interface."""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from envguard.cli import main

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(HERE, "examples")
REFERENCE = os.path.join(EXAMPLES, ".env.example")
LOCAL = os.path.join(EXAMPLES, ".env.local")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_example_pair_exits_one_on_high(self):
        code, out, err = self.run_cli([REFERENCE, LOCAL])
        self.assertEqual(code, 1)
        self.assertIn("Codifyre AI envguard", out)
        self.assertIn("missing-key", out)

    def test_fail_on_none(self):
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--fail-on", "none"])
        self.assertEqual(code, 0)

    def test_fail_on_low(self):
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--fail-on", "low"])
        self.assertEqual(code, 1)

    def test_clean_pair_exits_zero(self):
        a = self.write("a.env", "A=1\nB=2\n")
        b = self.write("b.env", "A=3\nB=4\n")
        code, out, err = self.run_cli([a, b])
        self.assertEqual(code, 0, out)
        self.assertIn("Findings: none", out)

    def test_json_output(self):
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--format", "json", "--fail-on", "none"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["reference"], ".env.example")
        self.assertIn("matrix", payload)

    def test_markdown_output(self):
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--format", "md", "--fail-on", "none"])
        self.assertEqual(code, 0)
        self.assertIn("# Env check", out)

    def test_html_out_file(self):
        target = os.path.join(self.tmp.name, "report.html")
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--format", "html", "--out", target, "--fail-on", "none"])
        self.assertEqual(code, 0)
        self.assertIn("Wrote", out)
        with open(target, encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn("Codifyre AI", page)

    def test_single_file(self):
        code, out, err = self.run_cli([REFERENCE])
        self.assertEqual(code, 0)
        self.assertIn("Findings: none", out)

    def test_missing_file(self):
        code, out, err = self.run_cli([os.path.join(self.tmp.name, "nope.env")])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_unwritable_output(self):
        target = os.path.join(self.tmp.name, "missing-dir", "report.html")
        code, out, err = self.run_cli([REFERENCE, LOCAL, "--format", "html", "--out", target])
        self.assertEqual(code, 2)
        self.assertIn("cannot write", err)

    def test_version_flag(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as caught:
                main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("envguard 1.0.0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
