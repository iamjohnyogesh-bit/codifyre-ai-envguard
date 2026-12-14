"""Tests for the checks and the key matrix."""

import unittest

from envguard.checks import (
    build_matrix,
    count_by_severity,
    lint,
    looks_like_secret,
    overall_status,
)
from envguard.parser import parse_env

REFERENCE = parse_env(
    "APP_ENV=development\nDATABASE_URL=\nSMTP_HOST=\nSMTP_PORT=587\nJWT_SECRET=changeme\n",
    name=".env.example",
)


def codes(issues):
    return [issue.code for issue in issues]


class SecretTests(unittest.TestCase):
    def test_jwt_detected(self):
        value = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
        self.assertEqual(looks_like_secret(value), "jwt")

    def test_aws_key_detected(self):
        self.assertEqual(looks_like_secret("AKIAIOSFODNN7EXAMPLE"), "aws-access-key")

    def test_private_key_detected(self):
        self.assertEqual(looks_like_secret("-----BEGIN RSA PRIVATE KEY-----"), "private-key")

    def test_placeholders_ignored(self):
        for value in ("changeme", "your-token-here", "TODO", "", "true", "1234", "${SECRET}"):
            self.assertIsNone(looks_like_secret(value), value)

    def test_short_values_ignored(self):
        self.assertIsNone(looks_like_secret("abc123"))


class LintTests(unittest.TestCase):
    def test_missing_key(self):
        env = parse_env("APP_ENV=local\n", name=".env.local")
        issues = lint(env, REFERENCE)
        missing = [issue.key for issue in issues if issue.code == "missing-key"]
        self.assertIn("DATABASE_URL", missing)
        self.assertIn("JWT_SECRET", missing)

    def test_extra_key(self):
        env = parse_env("APP_ENV=local\nDEBUG=True\n", name=".env.local")
        issues = [issue for issue in lint(env, REFERENCE) if issue.code == "extra-key"]
        self.assertEqual([issue.key for issue in issues], ["DEBUG"])

    def test_empty_value_not_flagged_in_reference(self):
        self.assertNotIn("empty-value", codes(lint(REFERENCE)))

    def test_empty_value_flagged_in_other_files(self):
        env = parse_env("APP_ENV=\n", name=".env.local")
        self.assertIn("empty-value", codes(lint(env, REFERENCE)))

    def test_duplicate_key(self):
        env = parse_env("A=1\nA=2\n", name=".env.local")
        self.assertIn("duplicate-key", codes(lint(env, REFERENCE)))

    def test_case_collision(self):
        env = parse_env("Api_Key=1\nAPI_KEY=2\n", name=".env.local")
        self.assertIn("case-collision", codes(lint(env, REFERENCE)))

    def test_whitespace_value(self):
        env = parse_env("A= padded \n", name=".env.local")
        self.assertIn("whitespace-value", codes(lint(env, REFERENCE)))

    def test_unquoted_space(self):
        env = parse_env("A=hello world\n", name=".env.local")
        self.assertIn("unquoted-space", codes(lint(env, REFERENCE)))

    def test_quoted_space_is_fine(self):
        env = parse_env('A="hello world"\n', name=".env.local")
        self.assertNotIn("unquoted-space", codes(lint(env, REFERENCE)))

    def test_secret_flagged_outside_reference(self):
        token = "9f3c1a7e5b2d8c4f6a0e1b3d5c7f9a2e6b4d8c0f2a6e4b8d0c2f6a4e8b0d2c6f"
        env = parse_env(f"STRIPE_KEY={token}\n", name=".env.local")
        self.assertIn("secret-like", codes(lint(env, REFERENCE)))

    def test_secret_not_flagged_in_reference(self):
        token = "9f3c1a7e5b2d8c4f6a0e1b3d5c7f9a2e6b4d8c0f2a6e4b8d0c2f6a4e8b0d2c6f"
        env = parse_env(f"STRIPE_KEY={token}\n", name=".env.example")
        self.assertNotIn("secret-like", codes(lint(env)))

    def test_parse_errors_become_issues(self):
        env = parse_env("JUSTAWORD\n", name=".env.local")
        self.assertIn("parse-error", codes(lint(env, REFERENCE)))

    def test_issues_sorted_by_severity(self):
        env = parse_env("A=hello world\nA=2\nDEBUG=1\n", name=".env.local")
        severities = [issue.severity for issue in lint(env, REFERENCE)]
        order = {"high": 0, "medium": 1, "low": 2}
        self.assertEqual(severities, sorted(severities, key=lambda value: order[value]))

    def test_counts(self):
        env = parse_env("DEBUG=1\n", name=".env.local")
        counts = count_by_severity(lint(env, REFERENCE))
        self.assertGreaterEqual(counts["high"], 1)


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.local = parse_env("APP_ENV=local\nDATABASE_URL=pg://x\nSMTP_HOST=\nEXTRA=1\n", name=".env.local")
        self.matrix = build_matrix(REFERENCE, [self.local])

    def test_files_and_keys(self):
        self.assertEqual(self.matrix.files, [".env.example", ".env.local"])
        self.assertIn("SMTP_PORT", self.matrix.keys)
        self.assertIn("EXTRA", self.matrix.keys)

    def test_statuses(self):
        self.assertEqual(self.matrix.status("APP_ENV", ".env.example"), "ok")
        self.assertEqual(self.matrix.status("DATABASE_URL", ".env.example"), "empty")
        self.assertEqual(self.matrix.status("DATABASE_URL", ".env.local"), "ok")
        self.assertEqual(self.matrix.status("SMTP_PORT", ".env.local"), "missing")
        self.assertEqual(self.matrix.status("EXTRA", ".env.local"), "extra")
        self.assertEqual(self.matrix.status("EXTRA", ".env.example"), "missing")

    def test_counts_per_file(self):
        counts = self.matrix.counts(".env.local")
        self.assertEqual(counts["missing"], 2)  # SMTP_PORT and JWT_SECRET

    def test_overall_status_incomplete(self):
        self.assertEqual(overall_status(self.matrix), "incomplete")

    def test_complete_matrix(self):
        full = parse_env("A=1\nB=2\n", name="a.env")
        other = parse_env("A=3\nB=4\n", name="b.env")
        self.assertEqual(overall_status(build_matrix(full, [other])), "complete")

    def test_to_dict(self):
        payload = self.matrix.to_dict()
        self.assertEqual(payload["files"][0], ".env.example")
        self.assertIn("APP_ENV", payload["cells"])


if __name__ == "__main__":
    unittest.main()
