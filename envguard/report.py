"""Render envguard results as text, markdown, JSON or a single-file HTML page."""

from __future__ import annotations

import datetime as dt
import html
import json
from typing import Dict, List, Optional, Sequence

from . import __version__
from .checks import Issue, Matrix, count_by_severity, overall_status

STATUS_MARK = {"ok": "ok", "empty": "empty", "missing": "MISSING", "extra": "extra"}


def _width(keys: Sequence[str], minimum: int = 5) -> int:
    return max([minimum, *[len(key) for key in keys]])


def render_text(matrix: Matrix, issues: Sequence[Issue], reference: str) -> str:
    lines: List[str] = [f"Codifyre AI envguard {__version__}"]
    lines.append("Files:  " + ", ".join(
        f"{name}{' (reference)' if name == reference else ''}" for name in matrix.files
    ))
    counts = count_by_severity(issues)
    lines.append(
        f"Status: {overall_status(matrix)}   keys: {len(matrix.keys)}   "
        f"findings: {counts['high']} high, {counts['medium']} medium, {counts['low']} low"
    )
    lines.append("")

    width = _width(matrix.keys)
    header = "  " + "key".ljust(width) + "".join(f"  {name[:18]:>18}" for name in matrix.files)
    lines.append("Key matrix")
    lines.append(header)
    lines.append("  " + "-" * (len(header) - 2))
    for key in matrix.keys:
        row = "  " + key.ljust(width)
        for name in matrix.files:
            row += f"  {STATUS_MARK.get(matrix.status(key, name), '?'):>18}"
        lines.append(row)
    lines.append("")

    if not issues:
        lines.append("Findings: none. Every key is present and filled where it should be.")
        return "\n".join(lines)

    lines.append(f"Findings ({len(issues)})")
    for issue in issues:
        where = f" [{issue.key}]" if issue.key else ""
        lines.append(f"  {issue.severity.upper():<6} {issue.code}{where}")
        lines.append(f"         {issue.message}")
    return "\n".join(lines)


def render_markdown(matrix: Matrix, issues: Sequence[Issue], reference: str) -> str:
    counts = count_by_severity(issues)
    lines = ["# Env check", ""]
    lines.append(f"**Files:** " + ", ".join(
        f"{name}{' (reference)' if name == reference else ''}" for name in matrix.files
    ))
    lines.append(
        f"**Status:** {overall_status(matrix)} &middot; {len(matrix.keys)} keys &middot; "
        f"{counts['high']} high, {counts['medium']} medium, {counts['low']} low"
    )
    lines.append("")
    lines.append("| Key | " + " | ".join(matrix.files) + " |")
    lines.append("| --- | " + " | ".join(["---"] * len(matrix.files)) + " |")
    for key in matrix.keys:
        cells = [STATUS_MARK.get(matrix.status(key, name), "?") for name in matrix.files]
        lines.append(f"| `{key}` | " + " | ".join(cells) + " |")
    lines.append("")
    if issues:
        lines.append("## Findings")
        lines.append("")
        for issue in issues:
            lines.append(f"- **{issue.severity}** `{issue.code}` {issue.message}")
        lines.append("")
    return "\n".join(lines)


def render_json(matrix: Matrix, issues: Sequence[Issue], reference: str) -> str:
    payload = {
        "reference": reference,
        "status": overall_status(matrix),
        "severity_counts": count_by_severity(issues),
        "matrix": matrix.to_dict(),
        "issues": [issue.to_dict() for issue in issues],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


_CSS = """
:root{--bg:#0d1117;--panel:#161b22;--panel2:#1c2129;--border:#30363d;--text:#e6edf3;--muted:#8b949e;
--accent:#2f81f7;--ok:#3fb950;--warn:#d29922;--bad:#f85149;--shadow:0 1px 0 rgba(255,255,255,0.03);}
body.light{--bg:#f6f8fa;--panel:#fff;--panel2:#f0f3f6;--border:#d0d7de;--text:#1f2328;--muted:#59636e;
--accent:#0969da;--ok:#1a7f37;--warn:#9a6700;--bad:#cf222e;--shadow:0 1px 3px rgba(31,35,40,0.06);}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.5}
.wrap{max-width:1100px;margin:0 auto;padding:0 20px 56px}
.topbar{display:flex;align-items:center;gap:14px;padding:18px 0 16px;border-bottom:1px solid var(--border);margin-bottom:24px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:32px;height:32px;border-radius:8px;background:linear-gradient(135deg,#2f81f7,#8250df);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center}
.brand-name{font-weight:650}.brand-sub{color:var(--muted);font-size:13px}
.spacer{flex:1}
.toggle{border:1px solid var(--border);background:var(--panel);color:var(--text);border-radius:8px;padding:7px 12px;font-size:13px;cursor:pointer;font-family:inherit}
.toggle:hover{border-color:var(--accent);color:var(--accent)}
h1{font-size:22px;margin:0 0 4px;font-weight:650}
.sub{color:var(--muted);font-size:13px;margin:0 0 20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:24px}
.card{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:14px 16px;box-shadow:var(--shadow)}
.card .k{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:0.06em}
.card .v{font-size:23px;font-weight:650;margin-top:4px}
section{margin-bottom:26px}
section>h2{font-size:16px;margin:0 0 12px;font-weight:650}
.panel{background:var(--panel);border:1px solid var(--border);border-radius:10px;overflow:hidden;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--border);white-space:nowrap}
th{background:var(--panel2);font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:0.05em}
tbody tr:last-child td{border-bottom:none}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px}
.ok{color:var(--ok)}.empty{color:var(--warn)}.missing{color:var(--bad);font-weight:600}.extra{color:var(--muted)}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11.5px;font-weight:600;text-transform:uppercase}
.badge.high{background:rgba(248,81,73,0.16);color:var(--bad)}
.badge.medium{background:rgba(210,153,34,0.16);color:var(--warn)}
.badge.low{background:rgba(88,166,255,0.16);color:var(--accent)}
.issue{display:flex;gap:12px;padding:11px 14px;border-bottom:1px solid var(--border)}
.issue:last-child{border-bottom:none}
.issue .body{flex:1}
.issue .code{color:var(--muted);font-size:12.5px;margin-bottom:2px}
footer{color:var(--muted);font-size:12.5px;border-top:1px solid var(--border);padding-top:16px}
"""

_JS = """
(function(){var KEY='codifyre-envguard-theme';var btn=document.getElementById('theme-toggle');
try{if(window.localStorage.getItem(KEY)==='light'){document.body.classList.add('light');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('light')?'Dark mode':'Light mode';}
label();
btn.addEventListener('click',function(){var light=document.body.classList.toggle('light');
try{window.localStorage.setItem(KEY,light?'light':'dark');}catch(e){}label();});})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def build_report(
    matrix: Matrix,
    issues: Sequence[Issue],
    reference: str,
    generated_at: Optional[dt.datetime] = None,
) -> str:
    """Self-contained HTML page: dark by default, light toggle remembered."""
    stamp = generated_at or dt.datetime.now()
    counts = count_by_severity(issues)
    status = overall_status(matrix)

    cards = [
        ("Files", str(len(matrix.files)), f"{reference} is the reference"),
        ("Keys", str(len(matrix.keys)), "unique key names"),
        ("Status", status, "across every file"),
        ("High", str(counts["high"]), "must fix"),
        ("Medium", str(counts["medium"]), "should fix"),
        ("Low", str(counts["low"]), "worth a look"),
    ]
    card_html = "".join(
        f'<div class="card"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div>'
        f'<div class="sub" style="margin:0">{_esc(n)}</div></div>'
        for k, v, n in cards
    )

    head_cells = "".join(f"<th>{_esc(name)}</th>" for name in matrix.files)
    rows: List[str] = []
    for key in matrix.keys:
        cells = "".join(
            f'<td class="{matrix.status(key, name)}">{_esc(STATUS_MARK.get(matrix.status(key, name), "?"))}</td>'
            for name in matrix.files
        )
        rows.append(f'<tr><td class="mono">{_esc(key)}</td>{cells}</tr>')
    matrix_table = (
        f'<div class="panel"><table><thead><tr><th>Key</th>{head_cells}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )

    if issues:
        items = "".join(
            '<div class="issue">'
            f'<div><span class="badge {_esc(issue.severity)}">{_esc(issue.severity)}</span></div>'
            f'<div class="body"><div class="code">{_esc(issue.code)} &middot; {_esc(issue.file)}</div>'
            f"<div>{_esc(issue.message)}</div></div></div>"
            for issue in issues
        )
        issues_panel = f'<div class="panel">{items}</div>'
    else:
        issues_panel = '<div class="panel"><div style="padding:18px;color:var(--muted)">No findings.</div></div>'

    head = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>envguard - environment key matrix</title>\n<style>" + _CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="wrap">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        '<div><div class="brand-name">Codifyre AI</div>'
        f'<div class="brand-sub">envguard {_esc(__version__)}</div></div></div>'
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Light mode</button></div>'
        "<h1>Environment key matrix</h1>"
        f'<p class="sub">{_esc(", ".join(matrix.files))} &middot; generated '
        f"{_esc(stamp.strftime('%Y-%m-%d %H:%M'))}</p>"
        f'<div class="grid">{card_html}</div>'
        f"<section><h2>Keys by file</h2>{matrix_table}</section>"
        f"<section><h2>Findings</h2>{issues_panel}</section>"
        "<footer>Built by Codifyre AI &middot; envguard " + _esc(__version__)
        + " &middot; MIT licensed &middot; values are never shown, only key names and status.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + _JS + "</script>\n</body>\n</html>\n"
