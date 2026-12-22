"""Build a public-ready PDF report combining the CFO Memo, Analysis Report, and AI Judgment section."""

from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

from src.config import DOCS_DIR, PROJECT_ROOT, REPORTS_DIR

EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def _md_to_html(md_text: str) -> str:
    """Lightweight Markdown-to-HTML converter for headings, tables, lists, code, and bold."""
    lines = md_text.splitlines()
    out: list[str] = []
    in_table = False
    in_list = False
    in_code = False

    def inline_fmt(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
        s = re.sub(r"\[([^\]]+)\]\(file:///[^)]+\)", r"<strong>\1</strong>", s)
        return s

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                out.append("<pre><code>")
                in_code = True
            continue
        if in_code:
            out.append(html.escape(line))
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                continue
            if not in_table:
                out.append("<table><thead><tr>" + "".join(f"<th>{inline_fmt(c)}</th>" for c in cells) + "</tr></thead><tbody>")
                in_table = True
            else:
                out.append("<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in cells) + "</tr>")
            continue
        elif in_table:
            out.append("</tbody></table>")
            in_table = False

        if re.match(r"^(\d+\.|-)\s+", stripped):
            if not in_list:
                out.append("<ul>")
                in_list = True
            item = re.sub(r"^(\d+\.|-)\s+", "", stripped)
            out.append(f"<li>{inline_fmt(item)}</li>")
            continue
        elif in_list:
            out.append("</ul>")
            in_list = False

        if stripped == "---":
            out.append("<hr/>")
        elif stripped.startswith("### "):
            out.append(f"<h3>{inline_fmt(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            out.append(f"<h2>{inline_fmt(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            out.append(f"<h1>{inline_fmt(stripped[2:])}</h1>")
        elif stripped:
            out.append(f"<p>{inline_fmt(stripped)}</p>")

    if in_table:
        out.append("</tbody></table>")
    if in_list:
        out.append("</ul>")
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def build_pdf() -> Path:
    cfo_md = (REPORTS_DIR / "cfo_memo.md").read_text(encoding="utf-8")
    analysis_md = (REPORTS_DIR / "analysis_report.md").read_text(encoding="utf-8")
    ai_md = (DOCS_DIR / "ai_usage_and_checks.md").read_text(encoding="utf-8")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Zippto Intelligence — Executive Report & CFO Memo</title>
<style>
  @page {{ size: A4; margin: 13mm 15mm 13mm 15mm; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; color: #0F172A; font-size: 9.6pt; line-height: 1.38; }}
  h1 {{ font-size: 16pt; color: #0F172A; border-bottom: 2px solid #FF5A1F; padding-bottom: 3px; margin-top: 0; margin-bottom: 6px; }}
  h2 {{ font-size: 11.8pt; color: #1E293B; margin-top: 10px; margin-bottom: 4px; }}
  h3 {{ font-size: 10.2pt; color: #334155; margin-top: 8px; margin-bottom: 3px; }}
  p {{ margin: 4px 0; }}
  ul {{ margin: 3px 0 6px 18px; padding: 0; }}
  li {{ margin-bottom: 2px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 6px 0 10px 0; font-size: 8.8pt; }}
  th, td {{ border: 1px solid #CBD5E1; padding: 4px 6px; text-align: left; }}
  th {{ background-color: #F1F5F9; font-weight: 600; }}
  code {{ background: #F1F5F9; padding: 1px 4px; border-radius: 3px; font-family: Consolas, monospace; font-size: 8.8pt; }}
  hr {{ border: none; border-top: 1px solid #E2E8F0; margin: 10px 0; }}
  .page-break {{ page-break-before: always; }}
  .badge {{ display: inline-block; background: #FF5A1F; color: #fff; font-size: 8pt; font-weight: 600; padding: 2px 7px; border-radius: 4px; margin-bottom: 6px; }}
</style>
</head>
<body>
  <div class="badge">ZIPPTO INTELLIGENCE • PUBLIC EXECUTIVE REPORT</div>
  {_md_to_html(cfo_md)}
  <div class="page-break"></div>
  {_md_to_html(analysis_md)}
  <div class="page-break"></div>
  {_md_to_html(ai_md)}
</body>
</html>
"""
    html_path = REPORTS_DIR / "Zippto_Intelligence_Report.html"
    pdf_path = REPORTS_DIR / "Zippto_Intelligence_Report.pdf"
    html_path.write_text(html_doc, encoding="utf-8")

    subprocess.run(
        [
            str(EDGE_EXE),
            "--headless",
            "--disable-gpu",
            f"--print-to-pdf={pdf_path}",
            "--no-pdf-header-footer",
            html_path.as_uri(),
        ],
        check=True,
    )
    html_path.unlink(missing_ok=True)
    return pdf_path


if __name__ == "__main__":
    out = build_pdf()
    print(f"Generated PDF: {out} ({out.stat().st_size:,} bytes)")
