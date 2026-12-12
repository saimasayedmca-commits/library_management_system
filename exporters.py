"""CSV and PDF export (no GUI code here)."""
import csv
import re
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.settings import APP_NAME
from exceptions import ValidationError
from utils import format_cell

_XML_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean_pdf_text(text: str, max_chars: int | None = None) -> str:
    """Strip invalid XML control characters, optionally truncate, and escape for ReportLab."""
    cleaned = _XML_CONTROL_RE.sub("", text)
    if max_chars is not None and len(cleaned) > max_chars:
        cleaned = cleaned[: max(1, max_chars - 3)].rstrip() + "..."
    return escape(cleaned).replace("\r\n", "\n").replace("\n", "<br/>")


def export_csv(path, headers, rows) -> int:
    """Write a UTF-8 (Excel friendly) CSV file. Returns the number of data rows."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header_list = ["" if h is None else str(h) for h in headers]
    row_list = list(rows)

    with open(out_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(header_list)
        for row in row_list:
            writer.writerow([format_cell(v) for v in row])
    return len(row_list)


def export_pdf(path, title, headers, rows) -> int:
    """Write a landscape A4 PDF table with repeating header row."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header_list = ["" if h is None else str(h) for h in headers]
    row_list = list(rows)
    safe_title = "" if title is None else str(title)

    if row_list and not header_list:
        raise ValidationError("Cannot export rows to PDF without column headers.")

    doc = SimpleDocTemplate(str(out_path), pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=14 * mm, bottomMargin=12 * mm, title=safe_title)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(_clean_pdf_text(safe_title), styles["Title"]),
        Paragraph(
            f"{_clean_pdf_text(APP_NAME)} &nbsp;|&nbsp; Generated {datetime.now():%Y-%m-%d %H:%M} "
            f"&nbsp;|&nbsp; {len(row_list)} record(s)",
            styles["Normal"],
        ),
        Spacer(1, 6 * mm),
    ]

    if not row_list or not header_list:
        story.append(Paragraph("No records found.", styles["Normal"]))
        doc.build(story)
        return len(row_list)

    font_size = 7.5 if len(header_list) > 8 else 9
    leading = font_size + 2
    cell = ParagraphStyle("cell", parent=styles["Normal"], fontSize=font_size, leading=leading)
    head = ParagraphStyle("head", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")

    col_count = len(header_list)
    # Column widths proportional to content length (clamped so none is tiny/huge)
    weights = []
    for i, h in enumerate(header_list):
        sample_lengths = [len(format_cell(r[i])) if i < len(r) else 0 for r in row_list[:200]]
        longest = max([len(h)] + sample_lengths)
        weights.append(min(max(longest, 5), 40))
    available = landscape(A4)[0] - 24 * mm
    widths = [available * w / sum(weights) for w in weights]

    # Cap per-cell text to fit safely within a single page height so ReportLab never hits LayoutError.
    max_lines = max(10, int(420 / leading))
    col_char_limits = [max(200, int((w / font_size) * 1.6) * max_lines) for w in widths]

    data = [[Paragraph(_clean_pdf_text(h, 200), head) for h in header_list]]
    for row in row_list:
        cells = []
        for i in range(col_count):
            val = row[i] if i < len(row) else None
            cells.append(Paragraph(_clean_pdf_text(format_cell(val), col_char_limits[i]), cell))
        data.append(cells)

    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    doc.build(story)
    return len(row_list)
