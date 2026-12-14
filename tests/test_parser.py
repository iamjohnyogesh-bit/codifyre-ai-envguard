"""Tests for dotenv parsing."""

import os
import tempfile
import unittest

from envguard.parser import parse_env, read_env


class ParseTests(unittest.TestCase):
    def test_simple_pairs(self):
        env = parse_env("A=1\nB=two\n")
        self.assertEqual(env.keys, ["A", "B"])
        self.assertEqual(env.mapping(), {"A": "1", "B": "two"})

    def test_comments_and_blank_lines_skipped(self):
        env = parse_env("# comment\n\nA=1\n   \n# trailing\n")
        self.assertEqual(env.keys, ["A"])
        self.assertEqual(env.entries[0].line, 3)

    def test_export_prefix(self):
        env = parse_env("export A=1\n")
        self.assertEqual(env.entries[0].key, "A")
        self.assertTrue(env.entries[0].exported)
        self.assertEqual(env.entries[0].value, "1")

    def test_double_quotes(self):
        env = parse_env('A="hello world"\n')
        entry = env.entries[0]
        self.assertEqual(entry.value, "hello world")
        self.assertTrue(entry.quoted)

    def test_single_quotes_keep_escapes_literal(self):
        env = parse_env("A='line\\nbreak'\n")
        self.assertEqual(env.entries[0].value, "line\\nbreak")

    def test_double_quotes_expand_newline(self):
        env = parse_env('A="line\\nbreak"\n')
        self.assertEqual(env.entries[0].value, "line\nbreak")

    def test_inline_comment_unquoted(self):
        env = parse_env("A=1 # note\n")
        self.assertEqual(env.entries[0].value, "1")
        self.assertTrue(env.entries[0].had_inline_comment)

    def test_inline_comment_quoted_is_kept(self):
        env = parse_env('A="1 # not a comment"\n')
        self.assertEqual(env.entries[0].value, "1 # not a comment")

    def test_empty_value(self):
        env = parse_env("A=\n")
        self.assertEqual(env.entries[0].value, "")

    def test_duplicates_detected(self):
        env = parse_env("A=1\nB=2\nA=3\n")
        self.assertEqual(env.duplicates(), ["A"])
        self.assertEqual(env.mapping()["A"], "3")
        self.assertEqual(env.get("A").line, 3)

    def test_line_without_equals_is_an_error(self):
        env = parse_env("JUSTAWORD\n")
        self.assertEqual(env.entries, [])
        self.assertEqual(len(env.errors), 1)

    def test_empty_key_is_an_error(self):
        env = parse_env("=value\n")
        self.assertEqual(env.entries, [])
        self.assertEqual(len(env.errors), 1)

    def test_value_containing_equals(self):
        env = parse_env("A=base64==\n")
        self.assertEqual(env.entries[0].value, "base64==")

    def test_read_env_from_disk(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".env", delete=False, encoding="utf-8")
        handle.write("A=1\n")
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        env = read_env(handle.name)
        self.assertEqual(env.keys, ["A"])
        self.assertTrue(env.name.endswith(".env"))


if __name__ == "__main__":
    unittest.main()
