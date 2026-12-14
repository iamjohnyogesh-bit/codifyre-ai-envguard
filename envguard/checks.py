"""The checks envguard runs, plus the multi-environment key matrix."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .parser import EnvFile

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# Values that look like real credentials rather than placeholders.
_SECRET_PATTERNS = (
    ("aws-access-key", re.compile(r"^AKIA[0-9A-Z]{16}$")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"^eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}$")),
    ("hex-token", re.compile(r"^[0-9a-fA-F]{32,}$")),
    ("long-token", re.compile(r"^[A-Za-z0-9_\-]{40,}$")),
)

# Values that are obviously placeholders and should not be flagged.
_PLACEHOLDER = re.compile(
    r"^(changeme|change-me|your[-_].*|xxx+|todo|placeholder|<.*>|\$\{.*\}|example.*|dummy|none|null|true|false|\d+)$",
    re.IGNORECASE,
)


@dataclass
class Issue:
    """One finding about one key in one file."""

    code: str
    severity: str
    key: str
    message: str
    file: str

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "key": self.key,
            "message": self.message,
            "file": self.file,
        }


def looks_like_secret(value: str) -> Optional[str]:
    """Return the pattern name when a value looks like a real credential."""
    text = value.strip()
    if len(text) < 20 or _PLACEHOLDER.match(text):
        return None
    for name, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            return name
    return None


def _has_outer_space(value: str) -> bool:
    return value != value.strip()


def lint(env: EnvFile, reference: Optional[EnvFile] = None) -> List[Issue]:
    """Check one env file, optionally against a reference template."""
    issues: List[Issue] = []
    is_reference = reference is None or reference.name == env.name

    for error in env.errors:
        issues.append(Issue("parse-error", "medium", "", error, env.name))

    for key in env.duplicates():
        issues.append(
            Issue("duplicate-key", "medium", key, f"'{key}' is set more than once; the last value wins", env.name)
        )

    lowered: Dict[str, List[str]] = {}
    for entry in env.entries:
        lowered.setdefault(entry.key.lower(), []).append(entry.key)
    for variants in lowered.values():
        if len(set(variants)) > 1:
            issues.append(
                Issue(
                    "case-collision",
                    "medium",
                    variants[0],
                    "keys differ only by case: " + ", ".join(sorted(set(variants))),
                    env.name,
                )
            )

    for entry in env.entries:
        if not entry.value and not is_reference:
            issues.append(Issue("empty-value", "medium", entry.key, f"'{entry.key}' has no value", env.name))
        if entry.padded or _has_outer_space(entry.value):
            issues.append(
                Issue("whitespace-value", "low", entry.key, f"'{entry.key}' has leading or trailing spaces", env.name)
            )
        if not entry.quoted and " " in entry.value.strip() and entry.value.strip():
            issues.append(
                Issue(
                    "unquoted-space",
                    "low",
                    entry.key,
                    f"'{entry.key}' has spaces and is not quoted, so loaders will truncate it",
                    env.name,
                )
            )
        if not is_reference:
            pattern = looks_like_secret(entry.value)
            if pattern:
                issues.append(
                    Issue(
                        "secret-like",
                        "high",
                        entry.key,
                        f"'{entry.key}' looks like a real credential ({pattern}); it should not live in a shared file",
                        env.name,
                    )
                )

    if reference is not None and reference.name != env.name:
        reference_keys = set(reference.keys)
        file_keys = set(env.keys)
        for key in sorted(reference_keys - file_keys):
            issues.append(
                Issue("missing-key", "high", key, f"'{key}' is in {reference.name} but not in {env.name}", env.name)
            )
        for key in sorted(file_keys - reference_keys):
            issues.append(
                Issue("extra-key", "low", key, f"'{key}' is in {env.name} but not in {reference.name}", env.name)
            )

    issues.sort(key=lambda issue: (SEVERITY_ORDER.get(issue.severity, 3), issue.code, issue.key))
    return issues


def count_by_severity(issues: Sequence[Issue]) -> Dict[str, int]:
    counts = {"high": 0, "medium": 0, "low": 0}
    for issue in issues:
        counts[issue.severity] = counts.get(issue.severity, 0) + 1
    return counts


@dataclass
class Matrix:
    """Key-by-file grid: does every environment have every key, and is it filled?"""

    files: List[str]
    keys: List[str]
    cells: Dict[str, Dict[str, str]] = field(default_factory=dict)

    def status(self, key: str, file: str) -> str:
        return self.cells.get(key, {}).get(file, "missing")

    def counts(self, file: str) -> Dict[str, int]:
        result = {"ok": 0, "empty": 0, "missing": 0, "extra": 0}
        for key in self.keys:
            result[self.status(key, file)] = result.get(self.status(key, file), 0) + 1
        return result

    def to_dict(self) -> dict:
        return {
            "files": list(self.files),
            "keys": list(self.keys),
            "cells": {key: dict(row) for key, row in self.cells.items()},
        }


def build_matrix(reference: EnvFile, others: Sequence[EnvFile]) -> Matrix:
    """Build the key matrix across the reference and every other file."""
    files = [reference.name] + [env.name for env in others]
    keys: List[str] = []
    for env in [reference, *others]:
        for key in env.keys:
            if key not in keys:
                keys.append(key)

    cells: Dict[str, Dict[str, str]] = {}
    for key in keys:
        row: Dict[str, str] = {}
        for env in [reference, *others]:
            entry = env.get(key)
            only_elsewhere = env is not reference and key not in reference.keys
            if only_elsewhere:
                # A key the reference does not know about is an addition to review.
                row[env.name] = "extra" if entry is not None else "missing"
            elif entry is None:
                row[env.name] = "missing"
            elif entry.value == "":
                row[env.name] = "empty"
            else:
                row[env.name] = "ok"
        cells[key] = row
    return Matrix(files=files, keys=keys, cells=cells)


def overall_status(matrix: Matrix) -> str:
    """One word for the whole comparison."""
    for key in matrix.keys:
        row = matrix.cells.get(key, {})
        values = set(row.values())
        if "missing" in values:
            return "incomplete"
        if "empty" in values and len(matrix.files) > 1:
            return "incomplete"
    return "complete"
