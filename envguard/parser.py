"""Read dotenv files the way they are actually written by hand."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Entry:
    """One KEY=value line, with the details the checks need."""

    key: str
    value: str
    line: int
    raw: str
    quoted: bool = False
    exported: bool = False
    had_inline_comment: bool = False
    padded: bool = False


@dataclass
class EnvFile:
    """A parsed dotenv file."""

    name: str
    path: str
    entries: List[Entry] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def keys(self) -> List[str]:
        return [entry.key for entry in self.entries]

    def mapping(self) -> Dict[str, str]:
        """Last value wins, which is what most dotenv loaders do."""
        return {entry.key: entry.value for entry in self.entries}

    def duplicates(self) -> List[str]:
        seen: Dict[str, int] = {}
        for entry in self.entries:
            seen[entry.key] = seen.get(entry.key, 0) + 1
        return sorted(key for key, count in seen.items() if count > 1)

    def get(self, key: str) -> Optional[Entry]:
        for entry in reversed(self.entries):
            if entry.key == key:
                return entry
        return None


def _split_value(text: str) -> Tuple[str, bool, bool]:
    """Split the right-hand side into (value, quoted, had_inline_comment)."""
    text = text.strip()
    if not text:
        return "", False, False
    if text[0] in ("'", '"'):
        quote = text[0]
        end = text.find(quote, 1)
        while end != -1 and text[end - 1] == "\\" and quote == '"':
            end = text.find(quote, end + 1)
        if end == -1:
            return text[1:], True, False
        inner = text[1:end]
        rest = text[end + 1 :].strip()
        if quote == '"':
            inner = inner.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
        return inner, True, bool(rest.startswith("#"))
    # Unquoted: an unescaped " #" starts a comment.
    for marker in (" #", "\t#"):
        index = text.find(marker)
        if index != -1:
            return text[:index].strip(), False, True
    return text, False, False


def parse_env(text: str, name: str = ".env", path: str = "") -> EnvFile:
    """Parse dotenv text into an EnvFile."""
    env = EnvFile(name=name, path=path or name)
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
            exported = True
        else:
            exported = False
        if "=" not in line:
            env.errors.append(f"{name}:{number}: no '=' in {raw.strip()!r}")
            continue
        key, _, rest = line.partition("=")
        key = key.strip()
        if not key:
            env.errors.append(f"{name}:{number}: empty key in {raw.strip()!r}")
            continue
        value, quoted, had_comment = _split_value(rest)
        # Unquoted values are trimmed by every loader, so remember whether the
        # file had stray spaces around them before they were trimmed away.
        if quoted:
            padded = value != value.strip()
        else:
            # Leading space in the value, or trailing whitespace at the end of the line.
            padded = rest[:1] in (" ", "\t") or raw != raw.rstrip(" \t")
        env.entries.append(
            Entry(
                key=key,
                value=value,
                line=number,
                raw=raw,
                quoted=quoted,
                exported=exported,
                had_inline_comment=had_comment,
                padded=padded,
            )
        )
    return env


def read_env(path: str, name: Optional[str] = None) -> EnvFile:
    """Read a dotenv file from disk."""
    with open(path, "r", encoding="utf-8-sig") as handle:
        text = handle.read()
    return parse_env(text, name=name or os.path.basename(path), path=path)
