"""Weekly report as a Word file (python-docx). Content comes from reports.data.build_report."""
import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.config import BODY_PT, FONT_NAME, HEADING_PT
from app.paths import logo_path
from app.reports.data import build_report


def _style_font(style, size, bold=None):
    style.font.name = FONT_NAME
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), FONT_NAME)


def new_document(landscape=False) -> Document:
    doc = Document()
    for name, size, bold in (("Normal", BODY_PT, None), ("Heading 1", HEADING_PT, True),
                             ("Heading 2", BODY_PT, True), ("Title", HEADING_PT, True),
                             ("List Bullet", BODY_PT, None)):
        _style_font(doc.styles[name], size, bold)
    sec = doc.sections[0]
    if landscape:
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(0.9))
    logo = logo_path()
    if logo:                                                 # header logo, loaded from assets/ at export time
        run = sec.header.paragraphs[0].add_run()
        run.add_picture(str(logo), height=Inches(0.8))
    return doc


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        cell.paragraphs[0].add_run(str(h)).bold = True
    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    return table


def _bullets(doc, lines):
    if not lines:
        doc.add_paragraph("\u2013")
    for line in lines:
        doc.add_paragraph(str(line), style="List Bullet")


def export_weekly_docx(conn, start, end, path, include_parts=True):
    rep = build_report(conn, start, end, include_parts)
    doc = new_document()

    t = doc.add_paragraph(style="Title")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.add_run(rep["title"])
    p = doc.add_paragraph()
    p.add_run("Week ending / duration: ").bold = True
    p.add_run(rep["duration"])
    p = doc.add_paragraph()
    p.add_run("Prepared by: ").bold = True
    p.add_run(rep["preparer"])

    doc.add_heading("Top Accomplishments", level=1)
    _bullets(doc, [f"{label}: {n}" for label, n in rep["accomplishments"]])

    doc.add_heading("Top Issues", level=1)
    _bullets(doc, rep["top_issues"])

    doc.add_heading("Key Accomplishments", level=1)
    doc.add_heading("Mechanical", level=2)
    any_mech = False
    for region, lines in rep["mechanical"]:
        if lines:
            any_mech = True
            p = doc.add_paragraph()
            p.add_run(region).bold = True
            _bullets(doc, lines)
    if not any_mech:
        _bullets(doc, [])
    doc.add_heading("Electrical", level=2)
    _bullets(doc, rep["electrical"])
    doc.add_heading("Air-conditions", level=2)
    _bullets(doc, rep["aircon"])

    doc.add_heading("Completed CRQs", level=1)
    _bullets(doc, rep["crqs"])

    doc.add_heading("Summary Table", level=1)
    add_table(doc, rep["summary_headers"], rep["summary_rows"])

    doc.add_heading("Total Sites per Province", level=1)
    doc.add_picture(io.BytesIO(rep["chart_png"]), width=Inches(6.0))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("Key Target for the coming Weeks", level=1)
    _bullets(doc, rep["key_targets"])

    doc.add_heading("Ongoing power projects", level=1)
    add_table(doc, ["System Role", "Progress", "Owner"], rep["projects"])

    if include_parts:
        doc.add_heading("Consumed Parts", level=1)
        doc.add_heading("Selected period", level=2)
        add_table(doc, ["Item", "Condition", "Quantity", "Unit"],
                  [[r["name"], r["item_condition"], f"{r['total']:g}", r["unit"]] for r in rep["parts_period"]])
        doc.add_heading("Overall (all dates)", level=2)
        add_table(doc, ["Item", "Condition", "Quantity", "Unit"],
                  [[r["name"], r["item_condition"], f"{r['total']:g}", r["unit"]] for r in rep["parts_overall"]])

    doc.save(str(path))
    return rep
