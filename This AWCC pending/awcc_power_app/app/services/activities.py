"""Saving, deleting and fetching daily activities."""
from datetime import date

from app.config import COUNT_ONLY_TYPES
from app.services import stock
from app.services.week_calendar import day_type as calc_day_type


def save_activity(conn, *, activity_date, shift, team_number, site_id, dg_id, region, activity_type,
                  category, description, performers, dg_hours=None, out_of_province=False,
                  parts=(), save_template=False, entry_date=None):
    """parts: iterable of dicts {item_id, qty, condition, direction, tag}. Returns the new activity id."""
    activity_date = str(activity_date)
    if not performers:
        raise ValueError("Select at least one employee for this activity.")
    if out_of_province and shift != "Day":
        raise ValueError("Out-of-province duty is Day Shift only.")
    with conn:
        kind = calc_day_type(conn, activity_date)
        cur = conn.execute(
            "INSERT INTO daily_activities(activity_date,entry_date,day_type,shift,team_number,visit_group_id,"
            "site_id,dg_id,region,activity_type,category,description,dg_hours,out_of_province) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (activity_date, str(entry_date or date.today()), kind, shift, team_number,
             f"{activity_date}|T{team_number}|{shift}", site_id, dg_id, region, activity_type, category,
             description.strip(), dg_hours, 1 if out_of_province else 0))
        act_id = cur.lastrowid
        conn.executemany("INSERT INTO activity_performers(activity_id,employee_id) VALUES (?,?)",
                         [(act_id, e) for e in dict.fromkeys(performers)])
        for p in parts:
            conn.execute("INSERT INTO activity_items_used(activity_id,item_id,qty,item_condition,direction,tag) "
                         "VALUES (?,?,?,?,?,?)",
                         (act_id, p["item_id"], p["qty"], p["condition"], p["direction"], p.get("tag", "")))
            if p["direction"] == "Dismantled to store":
                stock.add(conn, p["item_id"], "Old dismantled", p["qty"], act_id, "dismantled")
            elif p["condition"] in ("Old dismantled", "Repaired"):
                stock.remove(conn, p["item_id"], p["condition"], p["qty"], act_id, "installed")
        if save_template and description.strip():
            conn.execute("INSERT OR IGNORE INTO description_templates(text) VALUES (?)", (description.strip(),))
        if dg_id:
            refresh_dg(conn, dg_id)
    return act_id


def refresh_dg(conn, dg_id):
    """Recompute the DG's last service / checkup dates and hours from the activity history."""
    def last(kind):
        r = conn.execute("SELECT MAX(activity_date) d FROM daily_activities WHERE dg_id=? AND activity_type=?",
                         (dg_id, kind)).fetchone()
        return r["d"]
    hours = conn.execute("SELECT dg_hours FROM daily_activities WHERE dg_id=? AND dg_hours IS NOT NULL "
                         "ORDER BY activity_date DESC, id DESC LIMIT 1", (dg_id,)).fetchone()
    conn.execute("UPDATE site_dgs SET last_service_date=?, last_checkup_date=?, last_hours=? WHERE id=?",
                 (last("A Service"), last("Checkup"), hours["dg_hours"] if hours else None, dg_id))


def delete_activity(conn, activity_id):
    with conn:
        row = conn.execute("SELECT dg_id FROM daily_activities WHERE id=?", (activity_id,)).fetchone()
        stock.reverse_activity(conn, activity_id)
        conn.execute("DELETE FROM daily_activities WHERE id=?", (activity_id,))
        if row and row["dg_id"]:
            refresh_dg(conn, row["dg_id"])


_BASE_SQL = """
SELECT a.id, a.activity_date, a.day_type, a.shift, a.team_number, a.region, a.activity_type, a.category,
       a.description, a.dg_hours, a.out_of_province, s.id AS site_id, s.site_code, s.name AS site_name,
       COALESCE(d.capacity_text,'') AS capacity,
       (SELECT group_concat(e.name, ', ') FROM activity_performers p
          JOIN employees e ON e.id = p.employee_id WHERE p.activity_id = a.id) AS performers
FROM daily_activities a
JOIN sites s ON s.id = a.site_id
LEFT JOIN site_dgs d ON d.id = a.dg_id
WHERE a.activity_date BETWEEN ? AND ?
"""


def fetch_rows(conn, start, end, site_ids=None, exclude_types=()):
    """All activities in [start, end], oldest date first."""
    sql, args = _BASE_SQL, [str(start), str(end)]
    if site_ids is not None:
        if not site_ids:
            return []
        sql += f" AND a.site_id IN ({','.join('?' * len(site_ids))})"
        args += list(site_ids)
    if exclude_types:
        sql += f" AND a.activity_type NOT IN ({','.join('?' * len(exclude_types))})"
        args += list(exclude_types)
    sql += " ORDER BY a.activity_date, a.team_number, a.id"
    rows = [dict(r) for r in conn.execute(sql, args)]
    parts = parts_by_activity(conn, [r["id"] for r in rows])
    for r in rows:
        r["parts"] = parts.get(r["id"], "")
    return rows


def parts_by_activity(conn, ids):
    out = {}
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        q = ("SELECT u.activity_id, c.name, u.qty, u.item_condition, u.direction, u.tag FROM activity_items_used u "
             "JOIN item_catalog c ON c.id=u.item_id WHERE u.activity_id IN (%s) ORDER BY u.id" % ",".join("?" * len(chunk)))
        for r in conn.execute(q, chunk):
            txt = f"{r['name']} x{r['qty']:g} ({r['item_condition']}" + \
                  (", dismantled to store" if r["direction"] != "Installed" else "") + \
                  (f", {r['tag']}" if r["tag"] else "") + ")"
            out.setdefault(r["activity_id"], []).append(txt)
    return {k: "; ".join(v) for k, v in out.items()}


def listed_rows(rows):
    """Rows that may be listed individually in the weekly report (A Service rows are only counted)."""
    return [r for r in rows if r["activity_type"] not in COUNT_ONLY_TYPES]
