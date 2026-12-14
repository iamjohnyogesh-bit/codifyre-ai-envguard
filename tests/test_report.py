"""Tests for the text, markdown, JSON and HTML output."""

import datetime as dt
import json
import unittest

from envguard.checks import build_matrix, lint
from envguard.parser import parse_env
from envguard.report import build_report, render_json, render_markdown, render_text

REFERENCE = parse_env(
    "APP_ENV=development\nDATABASE_URL=\nSMTP_HOST=\nSMTP_PORT=587\nJWT_SECRET=changeme\n",
    name=".env.example",
)
LOCAL = parse_env(
    "APP_ENV=local\nDATABASE_URL=pg://x\nSMTP_HOST=\nEXTRA=1\nGREETING=hello world\n",
    name=".env.local",
)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.issues = lint(REFERENCE) + lint(LOCAL, REFERENCE)
        self.matrix = build_matrix(REFERENCE, [LOCAL])

    def test_text_header(self):
        text = render_text(self.matrix, self.issues, ".env.example")
        self.assertIn("Codifyre AI envguard", text)
        self.assertIn(".env.example (reference)", text)
        self.assertIn("Status: incomplete", text)

    def test_text_matrix_rows(self):
        text = render_text(self.matrix, self.issues, ".env.example")
        self.assertIn("SMTP_PORT", text)
        self.assertIn("MISSING", text)

    def test_text_findings(self):
        text = render_text(self.matrix, self.issues, ".env.example")
        self.assertIn("missing-key", text)
        self.assertIn("HIGH", text)

    def test_text_clean(self):
        clean_ref = parse_env("A=1\n", name="a.env")
        clean = parse_env("A=2\n", name="b.env")
        text = render_text(build_matrix(clean_ref, [clean]), lint(clean_ref) + lint(clean, clean_ref), "a.env")
        self.assertIn("Findings: none", text)

    def test_markdown_table(self):
        md = render_markdown(self.matrix, self.issues, ".env.example")
        self.assertIn("| Key | .env.example | .env.local |", md)
        self.assertIn("`SMTP_PORT`", md)

    def test_json_shape(self):
        payload = json.loads(render_json(self.matrix, self.issues, ".env.example"))
        self.assertEqual(payload["reference"], ".env.example")
        self.assertEqual(payload["status"], "incomplete")
        self.assertIn("matrix", payload)
        self.assertTrue(payload["issues"])

    def test_html_shell(self):
        page = build_report(self.matrix, self.issues, ".env.example",
                            generated_at=dt.datetime(2026, 12, 14, 9, 30))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", page)
        self.assertIn("2026-12-14 09:30", page)
        self.assertIn("MIT licensed", page)

    def test_html_theme_toggle(self):
        page = build_report(self.matrix, self.issues, ".env.example")
        self.assertIn('id="theme-toggle"', page)
        self.assertIn("localStorage", page)
        self.assertNotIn('<body class="light"', page)

    def test_html_has_no_external_assets(self):
        page = build_report(self.matrix, self.issues, ".env.example")
        for marker in ("<link", 'src="http', "@import"):
            self.assertNotIn(marker, page)

    def test_html_never_prints_values(self):
        secret = "9f3c1a7e5b2d8c4f6a0e1b3d5c7f9a2e6b4d8c0f2a6e4b8d0c2f6a4e8b0d2c6f"
        local = parse_env(f"STRIPE_KEY={secret}\n", name=".env.local")
        page = build_report(build_matrix(REFERENCE, [local]), lint(local, REFERENCE), ".env.example")
        self.assertNotIn(secret, page)

    def test_html_escapes_key_names(self):
        weird = parse_env("A<b>=1\n", name=".env.local")
        page = build_report(build_matrix(weird, []), lint(weird), ".env.local")
        self.assertIn("A&lt;b&gt;", page)
        self.assertNotIn("A<b>", page)


if __name__ == "__main__":
    unittest.main()
