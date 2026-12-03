"""Weekly report as an Excel file (openpyxl). Same content as the Word file (reports.data.build_report)."""
import math

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.config import BODY_PT, FONT_NAME, HEADING_PT
from app.paths import logo_path
from app.reports.data import build_report, fmt_date

BODY = Font(name=FONT_NAME, size=BODY_PT)
BOLD = Font(name=FONT_NAME, size=BODY_PT, bold=True)
HEAD = Font(name=FONT_NAME, size=HEADING_PT, bold=True)
THIN = Side(style="thin", color="999999")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
GREY = PatternFill("solid", fgColor="E7E6E6")
NCOLS = 7


class _Sheet:
    """Tiny row-by-row writer for the 'Weekly Report' sheet."""

    def __init__(self, ws):
        self.ws, self.row = ws, 1
        for col in "ABCDEFG":
            ws.column_dimensions[col].width = 20

    def text(self, value, font=BODY, bullet=False, align="left"):
        ws, r = self.ws, self.row
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=NCOLS)
        c = ws.cell(row=r, column=1, value=("\u2022 " if bullet else "") + str(value))
        c.font = font
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal=align)
        ws.row_dimensions[r].height = max(18, 17 * math.ceil(len(str(value)) / 120))
        self.row += 1

    def heading(self, value):
        self.row += 1
        self.text(value, HEAD)

    def table(self, headers, rows):
        for i, h in enumerate(headers, start=1):
            c = self.ws.cell(row=self.row, column=i, value=h)
            c.font, c.fill, c.border = BOLD, GREY, BORDER
        self.row += 1
        for row in rows:
            for i, v in enumerate(row, start=1):
                c = self.ws.cell(row=self.row, column=i, value=v)
                c.font, c.border = BODY, BORDER
                c.alignment = Alignment(wrap_text=True, vertical="top")
            self.row += 1


def _bullets(sh, lines):
    for line in (lines or ["\u2013"]):
        sh.text(line, bullet=bool(lines))


def export_weekly_xlsx(conn, start, end, path, include_parts=True):
    rep = build_report(conn, start, end, include_parts)
    wb = Workbook()

    # ---------- Sheet 1: Weekly Report (template order) ----------
    ws = wb.active
    ws.title = "Weekly Report"
    sh = _Sheet(ws)
    logo = logo_path()
    if logo:
        img = XLImage(str(logo))
        ratio = 70 / img.height
        img.height, img.width = 70, int(img.width * ratio)
        ws.add_image(img, "A1")
    sh.row = 5
    sh.text(rep["title"], HEAD, align="center")
    sh.text(f"Week ending / duration: {rep['duration']}", BOLD)
    sh.text(f"Prepared by: {rep['preparer']}", BOLD)

    sh.heading("Top Accomplishments")
    _bullets(sh, [f"{label}: {n}" for label, n in rep["accomplishments"]])
    sh.heading("Top Issues")
    _bullets(sh, rep["top_issues"])
    sh.heading("Key Accomplishments")
    sh.text("Mechanical", BOLD)
    any_mech = False
    for region, lines in rep["mechanical"]:
        if lines:
            any_mech = True
            sh.text(region, BOLD)
            _bullets(sh, lines)
    if not any_mech:
        _bullets(sh, [])
    sh.text("Electrical", BOLD)
    _bullets(sh, rep["electrical"])
    sh.text("Air-conditions", BOLD)
    _bullets(sh, rep["aircon"])
    sh.heading("Completed CRQs")
    _bullets(sh, rep["crqs"])
    sh.heading("Summary Table")
    sh.table(rep["summary_headers"], rep["summary_rows"])
    sh.heading("Total Sites per Province")
    chart_top = sh.row
    sh.row = chart_top + 17                              # room for the native chart (added below)
    sh.heading("Key Target for the coming Weeks")
    _bullets(sh, rep["key_targets"])
    sh.heading("Ongoing power projects")
    sh.table(["System Role", "Progress", "Owner"], rep["projects"])

    # ---------- Sheet 2: Activities (every listed entry, oldest first) ----------
    wa = wb.create_sheet("Activities")
    head = ["Date", "Day Type", "Region", "Site", "DG", "Activity Type", "Category", "Team", "Shift",
            "Description", "Performed by"]
    wa.append(head)
    for r in rep["listed_rows"]:
        wa.append([fmt_date(r["activity_date"]), r["day_type"], r["region"], r["site_name"], r["capacity"],
                   r["activity_type"], r["category"], r["team_number"], r["shift"], r["description"],
                   r["performers"] or ""])
    _finish_table(wa, head, [13, 16, 9, 30, 11, 16, 15, 7, 11, 60, 30])

    # ---------- Sheet 3: Summary (counts + native chart) ----------
    wsu = wb.create_sheet("Summary")
    wsu.append(rep["summary_headers"])
    for row in rep["summary_rows"]:
        wsu.append(row)
    _finish_table(wsu, rep["summary_headers"], [14, 10, 12, 12, 14, 18, 12], freeze=False)
    base = len(rep["summary_rows"]) + 4
    wsu.cell(row=base - 1, column=1, value="Total sites per province").font = HEAD
    wsu.cell(row=base, column=1, value="Province").font = BOLD
    wsu.cell(row=base, column=2, value="Sites").font = BOLD
    for i, (label, n) in enumerate(rep["chart_counts"], start=1):
        wsu.cell(row=base + i, column=1, value=label).font = BODY
        wsu.cell(row=base + i, column=2, value=n).font = BODY
    last = base + len(rep["chart_counts"])
    chart = BarChart()
    chart.type, chart.style, chart.title = "col", 10, "Total Sites per Province"
    chart.y_axis.title, chart.legend = "Sites", None
    chart.add_data(Reference(wsu, min_col=2, min_row=base, max_row=last), titles_from_data=True)
    chart.set_categories(Reference(wsu, min_col=1, min_row=base + 1, max_row=last))
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showVal = True
    chart.height, chart.width = 8, 16
    wsu.add_chart(chart, f"D{base - 1}")
    # the same chart on the report sheet itself
    chart2 = BarChart()
    chart2.type, chart2.style, chart2.title = "col", 10, "Total Sites per Province"
    chart2.y_axis.title, chart2.legend = "Sites", None
    chart2.add_data(Reference(wsu, min_col=2, min_row=base, max_row=last), titles_from_data=True)
    chart2.set_categories(Reference(wsu, min_col=1, min_row=base + 1, max_row=last))
    chart2.dataLabels = DataLabelList()
    chart2.dataLabels.showVal = True
    chart2.height, chart2.width = 8, 16
    ws.add_chart(chart2, f"A{chart_top + 1}")

    # ---------- Sheet 4: Parts Summary ----------
    if include_parts:
        wp = wb.create_sheet("Parts Summary")
        head = ["Scope", "Item", "Condition", "Quantity", "Unit"]
        wp.append(head)
        for r in rep["parts_period"]:
            wp.append([f"{fmt_date(rep['start'])} to {fmt_date(rep['end'])}", r["name"], r["item_condition"],
                       r["total"], r["unit"]])
        for r in rep["parts_overall"]:
            wp.append(["Overall", r["name"], r["item_condition"], r["total"], r["unit"]])
        _finish_table(wp, head, [28, 44, 16, 11, 8])

    wb.save(str(path))
    return rep


def _finish_table(ws, headers, widths, freeze=True):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    for row in ws.iter_rows():
        for c in row:
            c.font = BOLD if c.row == 1 else BODY
            c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row == 1:
                c.fill = GREY
    if freeze:
        ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=1, column=len(headers)).column_letter}{max(ws.max_row, 1)}"
