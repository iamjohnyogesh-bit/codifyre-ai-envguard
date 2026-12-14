"""Command line entry point for envguard."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional, Sequence

from . import __version__
from .checks import Issue, build_matrix, count_by_severity, lint
from .parser import EnvFile, read_env
from .report import build_report, render_json, render_markdown, render_text

PROG = "envguard"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Check dotenv files against a reference: missing keys, empty values, duplicates and secrets.",
        epilog="Example: envguard .env.example .env.local --out report.html",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("files", nargs="+", help="dotenv files; the first is the reference template")
    parser.add_argument(
        "--format",
        default="text",
        choices=("text", "md", "json", "html"),
        help="output format (default text)",
    )
    parser.add_argument("--out", "-o", default=None, help="write the report to this file instead of stdout")
    parser.add_argument("--fail-on", default="high", choices=("none", "low", "medium", "high"),
                        help="exit non-zero at or above this severity (default high)")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    envs: List[EnvFile] = []
    for path in args.files:
        try:
            envs.append(read_env(path))
        except OSError as error:
            print(f"error: cannot read {path}: {error}", file=sys.stderr)
            return 2

    reference = envs[0]
    issues: List[Issue] = []
    for env in envs:
        issues.extend(lint(env, reference if env is not reference else None))

    # De-duplicate identical findings (the same key reported by two rules is fine,
    # but a file read twice should not double count).
    seen = set()
    unique: List[Issue] = []
    for issue in issues:
        marker = (issue.code, issue.key, issue.file, issue.message)
        if marker in seen:
            continue
        seen.add(marker)
        unique.append(issue)
    unique.sort(key=lambda issue: ({"high": 0, "medium": 1, "low": 2}[issue.severity], issue.code, issue.key))

    matrix = build_matrix(reference, envs[1:])

    if args.format == "json":
        output = render_json(matrix, unique, reference.name)
    elif args.format == "md":
        output = render_markdown(matrix, unique, reference.name)
    elif args.format == "html":
        output = build_report(matrix, unique, reference.name)
    else:
        output = render_text(matrix, unique, reference.name)

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(output if output.endswith("\n") else output + "\n")
        except OSError as error:
            print(f"error: cannot write {args.out}: {error}", file=sys.stderr)
            return 2
        if args.format != "json":
            print(f"Wrote {args.out} ({len(matrix.keys)} keys, {len(unique)} findings)")
    else:
        print(output)

    return _exit_code(unique, args.fail_on)


def _exit_code(issues: Sequence[Issue], fail_on: str) -> int:
    if fail_on == "none":
        return 0
    order = {"low": 0, "medium": 1, "high": 2}
    threshold = order[fail_on]
    counts = count_by_severity(issues)
    for severity, rank in order.items():
        if rank >= threshold and counts.get(severity):
            return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
