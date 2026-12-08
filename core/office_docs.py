"""Modul pembuat dokumen Microsoft Office (.docx dan .xlsx) untuk AI Office.

Mengubah teks terstruktur Markdown menjadi dokumen Word (.docx) berformat rapi,
serta data tabel (CSV / Markdown table / JSON) menjadi spreadsheet Excel (.xlsx) profesional.
"""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any, List, Optional

import docx
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def _add_styled_run(p, text: str, bold: bool = False, italic: bool = False, code: bool = False, color: Optional[RGBColor] = None):
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if code:
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(180, 40, 40)
    elif color:
        run.font.color.rgb = color
    return run


def _render_inline_markdown(p, text: str):
    """Render inline markdown seperti **bold**, *italic*, dan `code` ke dalam run Word."""
    # Pattern untuk **bold**, *italic*, dan `code`
    tokens = re.split(r"(\*\*[^*]+?\*\*|\*[^*]+?\*|`[^`]+?`)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) >= 4:
            _add_styled_run(p, tok[2:-2], bold=True)
        elif tok.startswith("*") and tok.endswith("*") and len(tok) >= 2:
            _add_styled_run(p, tok[1:-1], italic=True)
        elif tok.startswith("`") and tok.endswith("`") and len(tok) >= 2:
            _add_styled_run(p, tok[1:-1], code=True)
        else:
            _add_styled_run(p, tok)


def _set_cell_background(cell, hex_color: str):
    """Set background color sel tabel Word."""
    shading_xml = f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'
    cell._tc.get_or_add_tcPr().append(parse_xml(shading_xml))


def _set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Set internal cell margins (padding)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


def markdown_to_docx(md_text: str, output_path: Path, title: str = "") -> Path:
    """Mengonversi teks Markdown menjadi dokumen Word (.docx) berformat rapi."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Margin standar (1 inch / 2.54 cm)
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    # Set gaya font default Normal
    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(11)
    style_normal.font.color.rgb = RGBColor(30, 41, 59)  # Slate-800

    lines = md_text.splitlines()
    in_code_block = False
    code_block_lines = []
    in_table = False
    table_rows: List[List[str]] = []

    def flush_table():
        nonlocal in_table, table_rows
        if not table_rows:
            in_table = False
            return
        # Pastikan jumlah kolom seragam
        cols_count = max(len(r) for r in table_rows)
        if cols_count == 0:
            in_table = False
            table_rows = []
            return

        table = doc.add_table(rows=len(table_rows), cols=cols_count)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = 'Table Grid'

        for row_idx, r_data in enumerate(table_rows):
            is_header = (row_idx == 0)
            row_cells = table.rows[row_idx].cells
            for col_idx in range(cols_count):
                val = r_data[col_idx] if col_idx < len(r_data) else ""
                cell = row_cells[col_idx]
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                _set_cell_margins(cell, top=120, bottom=120, left=150, right=150)

                if is_header:
                    _set_cell_background(cell, "1E293B")  # Navy dark
                    run = p.add_run(val)
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    run.font.size = Pt(10)
                else:
                    if row_idx % 2 == 1:
                        _set_cell_background(cell, "F8FAFC")  # Slate-50 zebra
                    _render_inline_markdown(p, val)
                    for r in p.runs:
                        r.font.size = Pt(10)

        doc.add_paragraph()  # Spasi setelah tabel
        in_table = False
        table_rows = []

    def flush_code_block():
        nonlocal in_code_block, code_block_lines
        if not code_block_lines:
            in_code_block = False
            return
        code_text = "\n".join(code_block_lines)
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.right_indent = Inches(0.2)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(6)
        run = p.add_run(code_text)
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(51, 65, 85)
        in_code_block = False
        code_block_lines = []

    if title:
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_before = Pt(0)
        p_title.paragraph_format.space_after = Pt(12)
        r_title = p_title.add_run(title)
        r_title.bold = True
        r_title.font.size = Pt(20)
        r_title.font.color.rgb = RGBColor(15, 23, 42)  # Slate-900

    idx = 0
    while idx < len(lines):
        line = lines[idx]
        stripped = line.strip()

        # Handle code block toggle
        if stripped.startswith("```"):
            if in_code_block:
                flush_code_block()
            else:
                if in_table:
                    flush_table()
                in_code_block = True
                code_block_lines = []
            idx += 1
            continue

        if in_code_block:
            code_block_lines.append(line)
            idx += 1
            continue

        # Handle table rows (| a | b |)
        if stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2:
            # Check if divider row like |---|---|
            parts = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.match(r"^:?-+:?$", p) for p in parts if p):
                # Ini baris separator markdown, abaikan tapi catat tabel aktif
                in_table = True
            else:
                in_table = True
                table_rows.append(parts)
            idx += 1
            continue
        elif in_table:
            flush_table()

        # Garis horizontal (--- atau ***)
        if re.match(r"^(?:---|\*\*\*|___)$", stripped):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run("―" * 40)
            r.font.color.rgb = RGBColor(203, 213, 225)
            idx += 1
            continue

        # Kosong
        if not stripped:
            idx += 1
            continue

        # Headings
        if stripped.startswith("#"):
            match = re.match(r"^(#{1,6})\s+(.*)$", stripped)
            if match:
                level = len(match.group(1))
                h_text = match.group(2)
                p = doc.add_paragraph()
                p.paragraph_format.keep_with_next = True

                sizes = {1: 18, 2: 15, 3: 13, 4: 12, 5: 11, 6: 11}
                p.paragraph_format.space_before = Pt(14 if level <= 2 else 10)
                p.paragraph_format.space_after = Pt(4)

                r = p.add_run(h_text)
                r.bold = True
                r.font.size = Pt(sizes.get(level, 11))
                colors = {
                    1: RGBColor(15, 23, 42),
                    2: RGBColor(30, 58, 138),  # Blue-900
                    3: RGBColor(15, 118, 110), # Teal-700
                }
                r.font.color.rgb = colors.get(level, RGBColor(51, 65, 85))
                idx += 1
                continue

        # Blockquote (> text)
        if stripped.startswith(">"):
            quote_text = re.sub(r"^>\s?", "", stripped)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.3)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            r_bar = p.add_run("┃ ")
            r_bar.font.color.rgb = RGBColor(99, 102, 241)  # Indigo
            r_bar.bold = True
            _render_inline_markdown(p, quote_text)
            idx += 1
            continue

        # Bullet list (- atau *)
        if re.match(r"^[-*]\s+(.*)$", stripped):
            item_text = re.sub(r"^[-*]\s+", "", stripped)
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            _render_inline_markdown(p, item_text)
            idx += 1
            continue

        # Numbered list (1. 2. dll)
        if re.match(r"^\d+\.\s+(.*)$", stripped):
            item_text = re.sub(r"^\d+\.\s+", "", stripped)
            p = doc.add_paragraph(style="List Number")
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            _render_inline_markdown(p, item_text)
            idx += 1
            continue

        # Regular paragraph
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4)
        _render_inline_markdown(p, stripped)
        idx += 1

    # Bersihkan buffer yang tersisa
    if in_table:
        flush_table()
    if in_code_block:
        flush_code_block()

    doc.save(str(output_path))
    return output_path


def _parse_tabular_data(content: str) -> List[List[Any]]:
    """Deteksi dan parse format CSV, Markdown Table, atau JSON array of arrays/objects."""
    text = content.strip()

    # 1. Coba JSON
    if (text.startswith("[") and text.endswith("]")) or (text.startswith("{") and text.endswith("}")):
        try:
            data = json.loads(text)
            if isinstance(data, list):
                if not data:
                    return []
                if isinstance(data[0], list):
                    return data
                if isinstance(data[0], dict):
                    headers = list(data[0].keys())
                    rows = [headers]
                    for item in data:
                        rows.append([item.get(h, "") for h in headers])
                    return rows
        except Exception:
            pass

    # 2. Coba Markdown Table (| a | b |)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if lines and lines[0].startswith("|") and lines[0].endswith("|"):
        table_rows = []
        for line in lines:
            if re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", line):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            table_rows.append(cells)
        if table_rows:
            return table_rows

    # 3. Default: Parse sebagai CSV / TSV
    dialect = csv.Sniffer().sniff(text[:4096]) if len(text) > 20 else csv.excel
    reader = csv.reader(io.StringIO(text), dialect=dialect)
    return [row for row in reader if row]


def csv_or_table_to_xlsx(content: str, output_path: Path, sheet_name: str = "Data") -> Path:
    """Mengonversi data tabel (CSV / Markdown table / JSON) menjadi spreadsheet Excel (.xlsx) rapi."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = _parse_tabular_data(content)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]  # Excel membatasi panjang nama sheet max 31 char
    ws.views.sheetView[0].showGridLines = True

    if not rows:
        ws.append(["(Tidak ada data)"])
        wb.save(str(output_path))
        return output_path

    # Styling definitions
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    fill_header = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")  # Slate-800
    align_header = Alignment(horizontal="center", vertical="center", wrap_text=True)

    font_data = Font(name="Calibri", size=10, color="0F172A")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    thin_border_side = Side(border_style="thin", color="CBD5E1")
    border_cell = Border(left=thin_border_side, right=thin_border_side, top=thin_border_side, bottom=thin_border_side)

    for row_idx, r_data in enumerate(rows, start=1):
        is_header = (row_idx == 1)
        row_values = []
        for val in r_data:
            # Otomatis deteksi tipe angka jika bukan header
            if not is_header and isinstance(val, str):
                v_clean = val.replace(",", "").replace("$", "").replace("Rp", "").strip()
                if re.match(r"^-?\d+$", v_clean):
                    try:
                        val = int(v_clean)
                    except ValueError:
                        pass
                elif re.match(r"^-?\d+\.\d+$", v_clean):
                    try:
                        val = float(v_clean)
                    except ValueError:
                        pass
            row_values.append(val)

        ws.append(row_values)
        current_row = ws[row_idx]

        for cell in current_row:
            cell.border = border_cell
            if is_header:
                cell.font = font_header
                cell.fill = fill_header
                cell.alignment = align_header
            else:
                cell.font = font_data
                if row_idx % 2 == 1:
                    cell.fill = fill_zebra
                if isinstance(cell.value, (int, float)):
                    cell.alignment = align_right
                else:
                    cell.alignment = align_left

    # Freeze header row
    ws.freeze_panes = "A2"

    # Set row height
    ws.row_dimensions[1].height = 26
    for r in range(2, len(rows) + 1):
        ws.row_dimensions[r].height = 20

    # Auto-adjust column widths
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    wb.save(str(output_path))
    return output_path


def read_docx_text(path: Path) -> str:
    """Membaca seluruh teks (paragraf dan tabel) dari berkas Word (.docx)."""
    doc = Document(str(path))
    lines: List[str] = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            lines.append(t)
    for table in doc.tables:
        lines.append("")
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            lines.append(" | ".join(cells))
        lines.append("")
    return "\n".join(lines).strip() or "(dokumen kosong)"


def read_xlsx_text(path: Path) -> str:
    """Membaca isi berkas Excel (.xlsx) sebagai representasi tabel teks."""
    wb = openpyxl.load_workbook(str(path), data_only=True)
    lines: List[str] = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        lines.append(f"=== Sheet: {sheet} ===")
        sheet_empty = True
        for row in ws.iter_rows(values_only=True):
            if any(v is not None for v in row):
                sheet_empty = False
                cells = [str(v).strip() if v is not None else "" for v in row]
                lines.append(" | ".join(cells))
        if sheet_empty:
            lines.append("(sheet kosong)")
        lines.append("")
    return "\n".join(lines).strip() or "(spreadsheet kosong)"

