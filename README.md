# Codifyre AI envguard

**Catch the missing environment variable before it crashes production.**

`envguard` reads your dotenv files, treats the first one as the reference
template, and tells you what does not line up: keys that are in the template but
missing from an environment, keys that appeared without anyone documenting them,
empty values, duplicate keys, values with stray spaces, and values that look like
real credentials sitting in a file that gets shared.

It also builds a key matrix across every file, so you can see at a glance which
environment is missing what.

No dependencies. Python 3.9+ and the standard library. Values are never printed,
only key names and status.

---

## Why this exists

`.env.example` drifts from `.env.local`, which drifts from what the deployment
actually sets. The failure is always the same shape: someone adds a key, adds it
to their own file, and the next deploy dies on a `KeyError` that took ten minutes
to find because the traceback pointed at the wrong line.

A key-by-key comparison takes a second and catches the whole class of problem
before the deploy. The same pass also catches the two things that hurt later:
duplicate keys (last one silently wins) and secrets pasted into a file that is
one `git add` away from a commit.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-envguard.git
cd codifyre-ai-envguard

# compare your local file against the template
python3 -m envguard examples/.env.example examples/.env.local

# write a shareable HTML report
python3 -m envguard examples/.env.example examples/.env.local --format html --out report.html
```

The first file is always the reference. Add as many others as you have
environments. Optional: `pip install -e .` gives you an `envguard` console
script.

## What the output looks like

Real output for the two example files, where `.env.local` is missing two mail
settings, has an undocumented extra key, a duplicated log level and two
credential-looking values:

```text
Codifyre AI envguard 1.0.0
Files:  .env.example (reference), .env.local
Status: incomplete   keys: 14   findings: 4 high, 3 medium, 3 low

Key matrix
  key                  .env.example          .env.local
  -----------------------------------------------------
  APP_NAME                       ok                  ok
  APP_ENV                        ok                  ok
  LOG_LEVEL                      ok                  ok
  DATABASE_URL                   ok                  ok
  REDIS_URL                   empty               empty
  SMTP_HOST                   empty             MISSING
  SMTP_PORT                      ok             MISSING
  SMTP_USER                   empty                  ok
  SMTP_PASSWORD               empty                  ok
  JWT_SECRET                     ok                  ok
  STRIPE_KEY                     ok                  ok
  SENTRY_DSN                  empty               empty
  DEBUG_TOOLBAR             MISSING               extra
  GREETING                  MISSING               extra

Findings (10)
  HIGH   missing-key [SMTP_HOST]
         'SMTP_HOST' is in .env.example but not in .env.local
  HIGH   missing-key [SMTP_PORT]
         'SMTP_PORT' is in .env.example but not in .env.local
  HIGH   secret-like [JWT_SECRET]
         'JWT_SECRET' looks like a real credential (hex-token); it should not live in a shared file
  HIGH   secret-like [STRIPE_KEY]
         'STRIPE_KEY' looks like a real credential (long-token); it should not live in a shared file
  MEDIUM duplicate-key [LOG_LEVEL]
         'LOG_LEVEL' is set more than once; the last value wins
  MEDIUM empty-value [REDIS_URL]
         'REDIS_URL' has no value
  MEDIUM empty-value [SENTRY_DSN]
         'SENTRY_DSN' has no value
  LOW    extra-key [DEBUG_TOOLBAR]
         'DEBUG_TOOLBAR' is in .env.local but not in .env.example
  LOW    extra-key [GREETING]
         'GREETING' is in .env.local but not in .env.example
  LOW    unquoted-space [GREETING]
         'GREETING' has spaces and is not quoted, so loaders will truncate it
```

## Exit codes, for CI

`envguard` exits `1` when it finds something at or above `--fail-on` (default
`high`), so it can gate a pipeline:

```bash
python3 -m envguard .env.example .env.production --fail-on high || exit 1
```

`--fail-on none` always exits `0`, which is useful when you only want the report.

## The HTML report

`--format html --out report.html` writes one self-contained file: summary cards
(files, keys, status, findings by severity), the key matrix with a colour per
status, and the findings list. Dark by default with a light toggle remembered in
`localStorage` inside a `try/catch`. No CDN, no fonts, no build step. It shows key
names and statuses only, never values, so it is safe to attach to a ticket.

## Options

| flag | meaning |
| --- | --- |
| `files...` | one or more dotenv files; the first is the reference template |
| `--format text\|md\|json\|html` | output format (default `text`) |
| `--out FILE` | write the report to a file instead of stdout |
| `--fail-on none\|low\|medium\|high` | exit non-zero at or above this severity (default `high`) |

## What it checks

| code | severity | what it means |
| --- | --- | --- |
| `missing-key` | high | a key in the reference is absent from this file |
| `secret-like` | high | the value matches a credential shape (JWT, AWS key, private key, long token) |
| `duplicate-key` | medium | the same key is set twice; the last value silently wins |
| `empty-value` | medium | the key exists but has no value |
| `case-collision` | medium | two keys differ only by case |
| `parse-error` | medium | a line that is not `KEY=value` |
| `unquoted-space` | low | an unquoted value contains spaces, so loaders truncate it |
| `whitespace-value` | low | leading or trailing spaces around a value |
| `extra-key` | low | a key this file has and the reference does not |

Placeholders are not flagged as secrets: `changeme`, `your-token-here`, `TODO`,
`${SECRET}`, `example...` and short values are all ignored, which is why a
template full of placeholders stays quiet.

## How it works

The parser handles what people actually write: comments, blank lines, `export`
prefixes, single and double quotes, `\n` inside double quotes, inline comments
after unquoted values, and values containing `=`. It records the line number of
every entry, so a duplicate points at the line that wins.

The matrix takes the union of keys across all files and marks each cell `ok`,
`empty`, `missing` or `extra`. A file that only another environment has is
`extra` there and `missing` in the reference, which is exactly how a reviewer
reads it.

## Project layout

```text
envguard/
  __init__.py     version
  __main__.py     python -m envguard
  cli.py          arguments, exit codes, file output
  parser.py       the dotenv reader
  checks.py       the rules, the secret shapes, the key matrix
  report.py       text, markdown, JSON and HTML output
examples/
  .env.example    a template with placeholders
  .env.local      a drifted local file
tests/
  test_parser.py  quoting, comments, duplicates, errors
  test_checks.py  every rule, secret shapes, the matrix
  test_report.py  text, markdown, JSON, HTML
  test_cli.py     end-to-end behaviour and exit codes
```

## Tests

61 unit and end-to-end tests on the standard library `unittest`:

```bash
python3 -m unittest discover -s tests -t . -v
```

## License

MIT. Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

---

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).
