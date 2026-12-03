"""Core tests: database, services, and the report rules (run: python -m pytest -q)."""
import os
import tempfile
from datetime import date
from pathlib import Path

import pytest
from docx import Document
from openpyxl import load_workbook

from app.db.connection import connect, set_setting
from app.reports.site_report import export_site_history
from app.reports.weekly_docx import export_weekly_docx
from app.reports.weekly_xlsx import export_weekly_xlsx
from app.services import activities, stock
from app.services.activities import save_activity
from app.services.search import site_history
from app.services.service_rules import evaluate
from app.services.week_calendar import day_type, shifts_for, week_end, week_start


@pytest.fixture()
def conn():
    d = tempfile.mkdtemp()
    c = connect(Path(d) / "t.db")
    c.execute("INSERT INTO sites(site_code,name,province,region) VALUES ('KDR-100','Zorshar','KDR','KDR')")
    c.execute("INSERT INTO sites(site_code,name,province,region) VALUES ('HLD-007','Lashkargah Test','HLD','HLD')")
    c.execute("INSERT INTO sites(site_code,name,province,region) VALUES ('KDR-200','Boldak Test','KDR','BLD')")
    c.execute("INSERT INTO site_dgs(site_id,capacity_text) VALUES (1,'13.5 kVA')")
    c.execute("INSERT INTO site_dgs(site_id,capacity_text) VALUES (2,'22 kVA')")
    c.execute("INSERT INTO site_dgs(site_id,capacity_text) VALUES (3,'18.2 kVA')")
    c.execute("INSERT INTO employees(name,role) VALUES ('Ahmad Test','DG Mechanic')")
    c.execute("INSERT INTO employees(name,role) VALUES ('Karim Test','Electrician')")
    c.commit()
    yield c
    c.close()


def _act(c, day, site, dg, typ, desc, cat="Mechanical", region="KDR", **kw):
    return save_activity(c, activity_date=day, shift="Day", team_number=1, site_id=site, dg_id=dg,
                         region=region, activity_type=typ, category=cat, description=desc,
                         performers=[1], **kw)


def test_week_is_thursday_to_wednesday():
    assert week_start("2026-10-15") == date(2026, 10, 15)         # a Thursday
    assert week_end("2026-10-17") == date(2026, 10, 21)           # Wednesday
    assert week_start("2026-10-21") == date(2026, 10, 15)


def test_day_types_and_shifts(conn):
    assert day_type(conn, "2026-10-16") == "Weekend Holiday"      # Friday
    assert day_type(conn, "2026-10-14") == "Working Day"
    set_setting(conn, "ramadan_start", "2027-02-18")
    set_setting(conn, "ramadan_end", "2027-03-19")
    assert day_type(conn, "2027-03-01") == "Ramadan"
    assert shifts_for("Ramadan") == ["Day", "Afternoon", "Night"]
    conn.execute("INSERT INTO calendar_days(day) VALUES ('2027-03-20')")
    assert day_type(conn, "2027-03-20") == "Official Holiday"


def test_service_rules():
    assert evaluate(None, None, None, "2026-10-20")[0] == 3
    assert evaluate("2026-10-10", None, 250, "2026-10-20")[0] == 0
    assert evaluate("2026-10-01", None, 250, "2026-10-20")[0] == 2      # 15+ days
    assert evaluate("2026-10-18", None, 150, "2026-10-20")[0] == 2      # hours outside 200-300


def test_dg_dates_follow_activities(conn):
    a = _act(conn, "2026-10-15", 1, 1, "A Service", "A service", dg_hours=250)
    dg = conn.execute("SELECT * FROM site_dgs WHERE id=1").fetchone()
    assert dg["last_service_date"] == "2026-10-15" and dg["last_hours"] == 250
    activities.delete_activity(conn, a)
    assert conn.execute("SELECT last_service_date FROM site_dgs WHERE id=1").fetchone()[0] is None


def test_store_rules(conn):
    item = conn.execute("SELECT id FROM item_catalog WHERE name='Radiator'").fetchone()[0]
    with pytest.raises(stock.InsufficientStock):          # installing an old part that is not in store
        _act(conn, "2026-10-15", 1, 1, "Installation", "x",
             parts=[{"item_id": item, "qty": 1, "condition": "Old dismantled", "direction": "Installed"}])
    assert conn.execute("SELECT COUNT(*) FROM daily_activities").fetchone()[0] == 0   # rolled back
    a = _act(conn, "2026-10-15", 1, 1, "Installation", "dismantled one",
             parts=[{"item_id": item, "qty": 2, "condition": "Old dismantled", "direction": "Dismantled to store"}])
    assert stock.get_qty(conn, item, "Old dismantled") == 2
    _act(conn, "2026-10-16", 2, 2, "Installation", "reused one",
         parts=[{"item_id": item, "qty": 1, "condition": "Old dismantled", "direction": "Installed", "tag": "T1"}])
    assert stock.get_qty(conn, item, "Old dismantled") == 1
    with pytest.raises(stock.InsufficientStock):          # cannot delete: stock already reused elsewhere
        activities.delete_activity(conn, a)


def _seed_week(c):
    _act(c, "2026-10-20", 1, 1, "Troubleshooting", "Replaced starter wire", region="KDR")
    _act(c, "2026-10-15", 1, 1, "A Service", "SECRET A SERVICE TEXT", region="KDR")
    _act(c, "2026-10-17", 2, 2, "Checkup", "Checked oil level", region="HLD")
    _act(c, "2026-10-18", 3, 3, "Refueling", "Added fuel", region="BLD")
    _act(c, "2026-10-19", 2, 2, "Troubleshooting", "Fixed breaker", cat="Electrical", region="HLD")
    _act(c, "2026-10-14", 1, 1, "Troubleshooting", "OUTSIDE RANGE", region="KDR")
    c.execute("INSERT INTO report_entries(section,entry_date,col1) VALUES ('top_issue','2026-10-16','Fuel shortage at remote site')")
    c.execute("INSERT INTO report_entries(section,entry_date,col1,col2,col3) VALUES ('project','2026-10-01','Solar','80%','Ahmad')")
    c.commit()


def test_weekly_docx_rules(conn, tmp_path):
    _seed_week(conn)
    out = tmp_path / "w.docx"
    rep = export_weekly_docx(conn, "2026-10-15", "2026-10-21", out)
    doc = Document(str(out))
    text = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        text += "\n" + "\n".join(c.text for r in t.rows for c in r.cells)
    assert "SECRET A SERVICE TEXT" not in text                    # A Service never listed
    assert "OUTSIDE RANGE" not in text                            # date range respected
    assert "Fuel shortage at remote site" in text
    order = [text.index(k) for k in ("Top Accomplishments", "Top Issues", "Key Accomplishments",
             "Completed CRQs", "Summary Table", "Total Sites per Province",
             "Key Target for the coming Weeks", "Ongoing power projects")]
    assert order == sorted(order)
    lines = [r["activity_date"] for r in rep["listed_rows"]]
    assert lines == sorted(lines)                                 # ascending
    assert len(doc.inline_shapes) == 1                            # province chart
    assert dict(rep["chart_counts"])["KDR/Kandahar"] == 1 and dict(rep["chart_counts"])["Boldak"] == 1
    assert doc.sections[0].header.paragraphs[0]._p.xpath(".//pic:pic")          # logo in header


def test_weekly_xlsx_rules(conn, tmp_path):
    _seed_week(conn)
    out = tmp_path / "w.xlsx"
    export_weekly_xlsx(conn, "2026-10-15", "2026-10-21", out)
    wb = load_workbook(out)
    assert wb.sheetnames[:3] == ["Weekly Report", "Activities", "Summary"]
    wa = wb["Activities"]
    dates = [wa.cell(row=r, column=1).value for r in range(2, wa.max_row + 1)]
    assert len(dates) == 4 and dates == sorted(dates, key=lambda d: date.fromisoformat(
        f"{d[7:]}-{ {'Oct': '10'}[d[3:6]] }-{d[:2]}"))
    blob = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value)
    assert "SECRET A SERVICE TEXT" not in blob and "OUTSIDE RANGE" not in blob
    assert wa.freeze_panes == "A2" and wa.auto_filter.ref
    assert len(wb["Summary"]._charts) == 1 and len(wb["Weekly Report"]._charts) == 1


def test_site_history_lists_everything(conn, tmp_path):
    _seed_week(conn)
    rows = site_history(conn, "Zorshar", "2026-10-14", "2026-10-21")
    assert [r["description"] for r in rows][:2] == ["OUTSIDE RANGE", "SECRET A SERVICE TEXT"]
    for ext in ("docx", "xlsx"):
        export_site_history(conn, "KDR-100", "2026-10-14", "2026-10-21", tmp_path / f"s.{ext}")
        assert (tmp_path / f"s.{ext}").stat().st_size > 1000


def test_bad_range(conn, tmp_path):
    with pytest.raises(ValueError):
        export_weekly_docx(conn, "2026-10-21", "2026-10-15", tmp_path / "x.docx")


def test_word_site_import(conn, tmp_path):
    from app.db.seed_import import import_sites
    d = Document()
    t = d.add_table(rows=1, cols=4)
    for i, h in enumerate(["Site ID", "Site Name", "DG Capacity", "Report Notes"]):
        t.rows[0].cells[i].text = h
    for row in [("UZN 5", "Tarin Kowt", "18.5 KVA", "Checked oil"), ("UZN 5", "Tarin Kowt", "18.5 KVA", ""),
                ("BS- 035", "Brand Shop Not site", "13.", ""), ("UZN 5", "Tarin Kowt", "22 KVA", "")]:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v
    d.save(str(tmp_path / "s.docx"))
    counts, log = import_sites(conn, tmp_path / "s.docx")
    assert counts["sites"] == 2 and counts["duplicates_removed"] == 1
    caps = [r[0] for r in conn.execute("SELECT capacity_text FROM site_dgs WHERE site_id=(SELECT id FROM sites WHERE site_code='UZN 5')")]
    assert sorted(caps) == ["18.2 kVA", "22 kVA"]                       # 18.5 corrected, multi-DG kept
    assert conn.execute("SELECT capacity_text FROM site_dgs WHERE site_id=(SELECT id FROM sites WHERE site_code='BS-035')").fetchone()[0] == "13.5 kVA"
    assert conn.execute("SELECT name FROM sites WHERE site_code='BS-035'").fetchone()[0] == "Brand Shop"
