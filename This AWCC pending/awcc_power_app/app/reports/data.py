"""Collects everything the weekly report needs. Used by BOTH the Word and the Excel exporter,
so the two files always match.

Report rules enforced here:
  1. every entry whose date is inside [start, end] is included;
  2. entries are sorted oldest date first;
  3. only verbatim database text is used (no generated sentences);
  4. A Service rows are counted, never listed; alert rows are never exported; the province chart shows sites.
"""
from datetime import date

from app.config import (CHART_LABELS, COUNT_ONLY_TYPES, DATE_FMT, DEFAULT_PREPARER, REGION_LABEL,
                        REPORT_TITLE, SUMMARY_GROUP, SUMMARY_ORDER)
from app.db.connection import get_setting
from app.reports.chart import province_chart_png
from app.services.activities import fetch_rows, listed_rows


def fmt_date(value) -> str:
    return date.fromisoformat(str(value)).strftime(DATE_FMT)


def activity_line(r) -> str:
    """One verbatim line: date - site (DG) - description - performed by."""
    site = r["site_name"] + (f" ({r['capacity']})" if r["capacity"] else "")
    parts = [fmt_date(r["activity_date"]), site]
    if r["description"]:
        parts.append(r["description"])
    if r["performers"]:
        parts.append(r["performers"])
    return " \u2013 ".join(parts)


def _entries(conn, section, start, end):
    if section == "project":
        q, args = "SELECT * FROM report_entries WHERE section='project' AND is_active=1 ORDER BY id", ()
    else:
        q = ("SELECT * FROM report_entries WHERE section=? AND is_active=1 AND entry_date BETWEEN ? AND ? "
             "ORDER BY entry_date, id")
        args = (section, str(start), str(end))
    return [dict(r) for r in conn.execute(q, args)]


def parts_summary(conn, start=None, end=None):
    q = ("SELECT c.name, u.item_condition, SUM(u.qty) AS total, c.unit FROM activity_items_used u "
         "JOIN item_catalog c ON c.id=u.item_id JOIN daily_activities a ON a.id=u.activity_id "
         "WHERE u.direction='Installed'")
    args = []
    if start is not None:
        q += " AND a.activity_date BETWEEN ? AND ?"
        args = [str(start), str(end)]
    q += " GROUP BY c.name, u.item_condition ORDER BY c.name, u.item_condition"
    return [dict(r) for r in conn.execute(q, args)]


def build_report(conn, start, end, include_parts=True) -> dict:
    start, end = str(start), str(end)
    if start > end:
        raise ValueError("Start date must not be after End date.")
    rows = fetch_rows(conn, start, end)                    # rule 1 + rule 2 (ascending)
    listed = listed_rows(rows)                             # rule 4: A Service rows are not listed

    sites_by_region = {code: set() for code, _ in CHART_LABELS}
    sites_by_group = {g: set() for g in SUMMARY_ORDER}
    refuelled, type_counts = set(), {g: {} for g in SUMMARY_ORDER}
    for r in rows:
        sites_by_region[r["region"]].add(r["site_id"])
        g = SUMMARY_GROUP[r["region"]]
        sites_by_group[g].add(r["site_id"])
        type_counts[g][r["activity_type"]] = type_counts[g].get(r["activity_type"], 0) + 1
        if r["activity_type"] == "Refueling":
            refuelled.add(r["site_id"])

    accomplishments = [(g, len(sites_by_group[g])) for g in ("KDR", "HLD", "UZN", "ZBL")]
    accomplishments.append(("Sites refueled", len(refuelled)))

    mechanical = {code: [] for code, _ in CHART_LABELS}
    electrical, aircon = [], []
    for r in listed:
        line = activity_line(r)
        if r["category"] == "Electrical":
            electrical.append(line)
        elif r["category"] == "Air-conditions":
            aircon.append(line)
        else:
            mechanical[r["region"]].append(line)

    summary_cols = ["A Service", "Checkup", "Installation", "Troubleshooting", "Refueling"]
    summary_rows = []
    for g in SUMMARY_ORDER:
        summary_rows.append([g, len(sites_by_group[g])] + [type_counts[g].get(c, 0) for c in summary_cols])
    chart_counts = [(label, len(sites_by_region[code])) for code, label in CHART_LABELS]

    return {
        "title": REPORT_TITLE,
        "start": start, "end": end,
        "duration": f"{fmt_date(start)} up to {fmt_date(end)}",
        "preparer": get_setting(conn, "preparer", DEFAULT_PREPARER),
        "accomplishments": accomplishments,
        "top_issues": [e["col1"] for e in _entries(conn, "top_issue", start, end)],
        "mechanical": [(REGION_LABEL[c], mechanical[c]) for c, _ in CHART_LABELS],
        "electrical": electrical,
        "aircon": aircon,
        "crqs": [e["col1"] for e in _entries(conn, "crq", start, end)],
        "summary_headers": ["Province", "Sites"] + summary_cols,
        "summary_rows": summary_rows,
        "chart_counts": chart_counts,
        "chart_png": province_chart_png(chart_counts),
        "key_targets": [e["col1"] for e in _entries(conn, "key_target", start, end)],
        "projects": [(e["col1"], e["col2"], e["col3"]) for e in _entries(conn, "project", start, end)],
        "listed_rows": listed,
        "parts_period": parts_summary(conn, start, end) if include_parts else None,
        "parts_overall": parts_summary(conn) if include_parts else None,
    }
