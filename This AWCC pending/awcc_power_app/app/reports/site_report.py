"""Site history export (.docx or .xlsx): everything done at the matching site(s) in a date range.
Unlike the weekly report this lists EVERY entry (A Service and Checkup included) because the purpose
is to show whether, when and by whom each site was serviced. Oldest date first, verbatim text only."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.config import BODY_PT, FONT_NAME, HEADING_PT
from app.db.connection import get_setting
from app.paths import logo_path
from app.reports.data import fmt_date
from app.reports.weekly_docx import add_table, new_document
from app.services.search import site_history

HEADERS = ["Date", "Site ID", "Site", "DG", "Activity Type", "Team / Shift", "Description",
           "Performed by", "Parts"]


def _rows(conn, query, start, end):
    data = site_history(conn, query, start, end)             # already oldest first
    return data, [[fmt_date(r["activity_date"]), r["site_code"], r["site_name"], r["capacity"],
                   r["activity_type"], f"Team {r['team_number']} / {r['shift']}", r["description"],
                   r["performers"] or "", r["parts"]] for r in data]


def export_site_history(conn, query, start, end, path):
    path = Path(path)
    data, rows = _rows(conn, query, start, end)
    preparer = get_setting(conn, "preparer", "Engineer Ehsanullah Habib")
    if path.suffix.lower() == ".xlsx":
        _xlsx(path, query, start, end, rows, preparer)
    else:
        _docx(path, query, start, end, rows, preparer)
    return data


def _docx(path, query, start, end, rows, preparer):
    doc = new_document(landscape=True)
    doc.add_heading("Site History Report", level=1)
    doc.add_paragraph(f"Site: {query}")
    doc.add_paragraph(f"Period: {fmt_date(start)} up to {fmt_date(end)}")
    doc.add_paragraph(f"Prepared by: {preparer}")
    add_table(doc, HEADERS, rows)
    doc.save(str(path))


def _xlsx(path, query, start, end, rows, preparer):
    wb = Workbook()
    ws = wb.active
    ws.title = "Site History"
    logo = logo_path()
    if logo:
        img = XLImage(str(logo))
        ratio = 60 / img.height
        img.height, img.width = 60, int(img.width * ratio)
        ws.add_image(img, "A1")
    ws["A5"], ws["A6"], ws["A7"] = "Site History Report", f"Site: {query}", \
        f"Period: {fmt_date(start)} up to {fmt_date(end)}"
    ws["A8"] = f"Prepared by: {preparer}"
    ws["A5"].font = Font(name=FONT_NAME, size=HEADING_PT, bold=True)
    for a in ("A6", "A7", "A8"):
        ws[a].font = Font(name=FONT_NAME, size=BODY_PT)
    head_row = 10
    thin = Side(style="thin", color="999999")
    for i, h in enumerate(HEADERS, start=1):
        c = ws.cell(row=head_row, column=i, value=h)
        c.font, c.fill = Font(name=FONT_NAME, size=BODY_PT, bold=True), PatternFill("solid", fgColor="E7E6E6")
    for r, row in enumerate(rows, start=head_row + 1):
        for i, v in enumerate(row, start=1):
            ws.cell(row=r, column=i, value=v)
    for row in ws.iter_rows(min_row=head_row, max_row=head_row + len(rows)):
        for c in row:
            c.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row > head_row:
                c.font = Font(name=FONT_NAME, size=BODY_PT)
    for i, w in enumerate([13, 12, 30, 11, 16, 16, 55, 28, 40], start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    ws.freeze_panes = ws.cell(row=head_row + 1, column=1)
    ws.auto_filter.ref = f"A{head_row}:I{head_row + max(len(rows), 1)}"
    wb.save(str(path))
