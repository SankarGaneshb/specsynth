#!/usr/bin/env python3
"""Reproducible Markdown-to-DOCX exporter for the SpecSynth Astronomy and Computing package."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
MANUSCRIPT_MD = ROOT / "manuscript" / "manuscript.md"
REFERENCES_BIB = ROOT / "manuscript" / "references.bib"
FIGURES_DIR = ROOT / "manuscript"
OUTPUT_DOCX = ROOT / "archive" / "specsynth_astronomy_and_computing.docx"


def parse_bibtex(bib_path: Path) -> dict[str, dict[str, str]]:
    """Parse BibTeX entries into a dict keyed by citation key."""
    text = bib_path.read_text(encoding="utf-8")
    entries: dict[str, dict[str, str]] = {}
    pattern = re.compile(r"@(\w+)\s*\{\s*([^,]+)\s*,", re.MULTILINE)
    matches = list(pattern.finditer(text))
    for i, m in enumerate(matches):
        entry_type = m.group(1).lower()
        key = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end]
        fields: dict[str, str] = {"type": entry_type, "key": key}
        for fm in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{[^{}]*\})*)\}", body, re.DOTALL):
            fname = fm.group(1).lower().strip()
            fval = re.sub(r"\s+", " ", fm.group(2)).strip()
            fields[fname] = fval
        entries[key] = fields
    return entries


def short_author(author_str: str) -> str:
    """Format BibTeX author field into short in-text citation surname."""
    if not author_str:
        return "Unknown"
    first = author_str.split(" and ")[0].strip()
    first = re.sub(r"[{}]", "", first)
    if "," in first:
        surname = first.split(",")[0].strip()
    else:
        parts = first.split()
        surname = parts[-1] if parts else first
    if " and " in author_str:
        others = author_str.split(" and ")
        if len(others) == 2 and "others" not in others[1].lower():
            second = re.sub(r"[{}]", "", others[1].strip())
            s2 = second.split(",")[0].strip() if "," in second else second.split()[-1]
            return f"{surname} & {s2}"
        return f"{surname} et al."
    return surname


def format_reference(fields: dict[str, str]) -> str:
    """Format a BibTeX entry as a clean reference string."""
    author = re.sub(r"[{}]", "", fields.get("author", "Unknown"))
    year = fields.get("year", "n.d.")
    title = re.sub(r"[{}]", "", fields.get("title", ""))
    venue = fields.get("journal") or fields.get("booktitle") or fields.get("publisher") or ""
    venue = re.sub(r"[{}]", "", venue)
    vol = fields.get("volume", "")
    pages = fields.get("pages", "")
    doi = fields.get("doi", "")
    parts = [f"{author} ({year}).", f"{title}."]
    if venue:
        v_str = venue
        if vol:
            v_str += f", {vol}"
        if pages:
            v_str += f", {pages}"
        parts.append(f"{v_str}.")
    if doi:
        parts.append(f"https://doi.org/{doi}")
    return " ".join(parts)


def resolve_citations(text: str, bib: dict[str, dict[str, str]], cited: list[str], missing: list[str]) -> str:
    """Replace [@key] or [@k1; @k2] with (Author, Year) and record cited keys."""
    def _repl(match: re.Match[str]) -> str:
        inner = match.group(1)
        keys = [k.strip().lstrip("@") for k in inner.split(";")]
        rendered = []
        for k in keys:
            if k in bib:
                if k not in cited:
                    cited.append(k)
                rendered.append(f"{short_author(bib[k].get('author', ''))}, {bib[k].get('year', 'n.d.')}")
            else:
                if k not in missing:
                    missing.append(k)
                rendered.append(f"MISSING:{k}")
        return "(" + "; ".join(rendered) + ")"

    return re.sub(r"\[(@[^\]]+)\]", _repl, text)


def add_formatted_runs(paragraph, text: str) -> None:
    """Add runs with basic **bold**, *italic*, `code`, and [link](url) support."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    tokens = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            run = paragraph.add_run(tok[2:-2])
            run.bold = True
        elif tok.startswith("*") and tok.endswith("*"):
            run = paragraph.add_run(tok[1:-1])
            run.italic = True
        elif tok.startswith("`") and tok.endswith("`"):
            run = paragraph.add_run(tok[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
        else:
            paragraph.add_run(tok)


def build_docx() -> None:
    bib = parse_bibtex(REFERENCES_BIB)
    lines = MANUSCRIPT_MD.read_text(encoding="utf-8").splitlines()

    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    cited_keys: list[str] = []
    missing_keys: list[str] = []
    embedded_figures = 0
    table_count = 0

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line or line == "---":
            i += 1
            continue

        # Display math block
        if line.startswith("$$") and line.endswith("$$") and len(line) > 4:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(line[2:-2].strip())
            r.italic = True
            i += 1
            continue

        # Image
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line)
        if img_match:
            caption, rel_path = img_match.group(1), img_match.group(2)
            img_path = FIGURES_DIR / rel_path
            if not img_path.is_file():
                raise FileNotFoundError(f"Missing figure: {img_path}")
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.add_run().add_picture(str(img_path), width=Inches(6.0))
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_cap = p_cap.add_run(caption)
            r_cap.italic = True
            r_cap.font.size = Pt(9.5)
            embedded_figures += 1
            i += 1
            continue

        # Markdown table
        if line.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            rows = []
            for tl in table_lines:
                cells = [c.strip() for c in tl.strip("|").split("|")]
                if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                    continue
                rows.append(cells)
            if rows:
                tbl = doc.add_table(rows=len(rows), cols=len(rows[0]))
                tbl.style = "Table Grid"
                for r_idx, row in enumerate(rows):
                    for c_idx, val in enumerate(row):
                        cell_p = tbl.cell(r_idx, c_idx).paragraphs[0]
                        resolved = resolve_citations(val, bib, cited_keys, missing_keys)
                        add_formatted_runs(cell_p, resolved)
                        if r_idx == 0:
                            for run in cell_p.runs:
                                run.bold = True
                table_count += 1
            continue

        # Headings
        if line.startswith("# "):
            h = doc.add_heading(line[2:].strip(), level=0)
            i += 1
            continue
        if line.startswith("## "):
            heading_text = line[3:].strip()
            doc.add_heading(heading_text, level=1)
            if heading_text == "References":
                for k in sorted(cited_keys, key=lambda x: short_author(bib[x].get("author", "")).lower()):
                    p_ref = doc.add_paragraph()
                    p_ref.paragraph_format.left_indent = Inches(0.35)
                    p_ref.paragraph_format.first_line_indent = Inches(-0.35)
                    add_formatted_runs(p_ref, format_reference(bib[k]))
            i += 1
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=2)
            i += 1
            continue

        # Bullet / numbered list
        if re.match(r"^[-*]\s+", line):
            p = doc.add_paragraph(style="List Bullet")
            resolved = resolve_citations(re.sub(r"^[-*]\s+", "", line), bib, cited_keys, missing_keys)
            add_formatted_runs(p, resolved)
            i += 1
            continue
        if re.match(r"^\d+\.\s+", line):
            p = doc.add_paragraph(style="List Number")
            resolved = resolve_citations(re.sub(r"^\d+\.\s+", "", line), bib, cited_keys, missing_keys)
            add_formatted_runs(p, resolved)
            i += 1
            continue

        # Normal paragraph
        p = doc.add_paragraph()
        resolved = resolve_citations(line, bib, cited_keys, missing_keys)
        add_formatted_runs(p, resolved)
        i += 1

    OUTPUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUTPUT_DOCX))

    print(f"DOCX generated: {OUTPUT_DOCX}")
    print(f"  Paragraphs     : {len(doc.paragraphs)}")
    print(f"  Tables         : {table_count}")
    print(f"  Figures        : {embedded_figures}")
    print(f"  Cited entries  : {len(cited_keys)}")
    print(f"  Missing keys   : {missing_keys}")
    if missing_keys:
        raise SystemExit(1)


if __name__ == "__main__":
    build_docx()
