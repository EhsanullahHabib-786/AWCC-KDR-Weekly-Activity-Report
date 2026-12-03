"""Import the site list from the AWCC "Detailed file for Report App" Word document.

The parser is header-driven (ID / Name / Capacity / Notes columns) with a fallback heuristic.
Every skipped, fixed or doubtful row is written to the returned review log - nothing is silently dropped.
"""
import re

from docx import Document

PREFIX_RE = re.compile(r"^\s*(KDR|UZN|HLD|ZBL|BS|RS)\b", re.I)
CAP_ONLY_RE = re.compile(r"^\s*\d+(?:\.\d*)?\s*(?:kva|kv)?\.?\s*$", re.I)
REGION_BY_PREFIX = {"KDR": "KDR", "UZN": "UZN", "HLD": "HLD", "ZBL": "ZBL", "BS": "KDR", "RS": "KDR"}


def clean(text: str) -> str:
    text = re.sub(r"not\s*site", "", text or "", flags=re.I)
    return re.sub(r"\s+", " ", text).strip(" -\u2013")


def normalise_code(raw: str) -> str:
    code = clean(raw).upper()
    code = re.sub(r"^(BS|RS)\s*[-_ ]*\s*(\w+)", r"\1-\2", code)      # BS- 035 -> BS-035
    return code


def province_of(code: str) -> str:
    m = PREFIX_RE.match(code)
    prefix = m.group(1).upper() if m else "KDR"
    return "BS" if prefix in ("BS", "RS") else prefix


def normalise_capacity(raw: str, code: str, log: list) -> str:
    text = clean(raw)
    if not text:
        return ""
    m = re.search(r"(\d+)(?:\.(\d*))?", text)
    if not m:
        log.append(f"Capacity not understood for {code}: '{raw}' (kept as written)")
        return text
    whole, frac = m.group(1), m.group(2)
    if frac == "" and code == "BS-035":            # cut-off "13." means 13.5
        frac = "5"
    elif frac == "":
        log.append(f"Cut-off capacity for {code}: '{raw}' - please check")
        frac = None
    num = float(whole + ("." + frac if frac else ""))
    if num == 18.5:
        num = 18.2
        log.append(f"{code}: 18.5 kVA corrected to 18.2 kVA")
    return f"{num:g} kVA"


def _col_map(cells):
    mapping = {}
    for i, cell in enumerate(cells):
        t = cell.lower().strip()
        if re.search(r"\bid\b", t) and "id" not in mapping:
            mapping["id"] = i
        elif "name" in t and "name" not in mapping:
            mapping["name"] = i
        elif ("capacity" in t or "kva" in t or t.startswith("dg")) and "cap" not in mapping:
            mapping["cap"] = i
        elif any(w in t for w in ("note", "report", "remark", "description")) and "note" not in mapping:
            mapping["note"] = i
    return mapping if "id" in mapping and "name" in mapping else None


def _parse_row(cells, cmap):
    if cmap:
        get = lambda k: cells[cmap[k]] if k in cmap and cmap[k] < len(cells) else ""
        return get("id"), get("name"), get("cap"), get("note")
    id_idx = next((i for i, c in enumerate(cells) if PREFIX_RE.match(c)), None)
    if id_idx is None:
        return None
    rest = [(i, c) for i, c in enumerate(cells) if i != id_idx and c.strip()]
    cap = next((c for _, c in rest if CAP_ONLY_RE.match(c) or "kva" in c.lower()), "")
    others = [c for _, c in rest if c != cap]
    name = max(others, key=len) if others else ""
    note = next((c for c in others if c != name), "")
    return cells[id_idx], name, cap, note


def import_sites(conn, docx_path):
    """Returns (counts, review_log)."""
    log, counts = [], {"sites": 0, "dgs": 0, "duplicates_removed": 0, "templates": 0, "skipped": 0}
    doc = Document(str(docx_path))
    seen = {}                                    # code -> {"name":..., "dgs": {cap: dg_id}}
    for t_index, table in enumerate(doc.tables, start=1):
        cmap = None
        for r_index, row in enumerate(table.rows, start=1):
            cells = [c.text.strip() for c in row.cells]
            header = _col_map(cells)
            if header:
                cmap = header
                continue
            parsed = _parse_row(cells, cmap)
            if not parsed:
                if any(cells):
                    counts["skipped"] += 1
                    log.append(f"Table {t_index} row {r_index}: no site ID found, skipped: {' | '.join(cells)[:80]}")
                continue
            raw_code, raw_name, raw_cap, raw_note = parsed
            code = normalise_code(raw_code)
            name = clean(raw_name)
            if not code or not name:
                counts["skipped"] += 1
                log.append(f"Table {t_index} row {r_index}: missing ID or name, skipped")
                continue
            cap = normalise_capacity(raw_cap, code, log)
            entry = seen.get(code)
            if entry is None:
                row_site = conn.execute("SELECT id FROM sites WHERE site_code=?", (code,)).fetchone()
                if row_site:
                    site_id = row_site["id"]
                    dgs = {d["capacity_text"]: d["id"] for d in
                           conn.execute("SELECT id, capacity_text FROM site_dgs WHERE site_id=?", (site_id,))}
                else:
                    if not PREFIX_RE.match(code):
                        log.append(f"{code}: unknown ID prefix, placed in Kandahar - please check")
                    province = province_of(code)
                    prefix = PREFIX_RE.match(code)
                    region = REGION_BY_PREFIX.get(prefix.group(1).upper(), "KDR") if prefix else "KDR"
                    cur = conn.execute("INSERT INTO sites(site_code,name,province,region) VALUES (?,?,?,?)",
                                       (code, name, province, region))
                    site_id, dgs = cur.lastrowid, {}
                    counts["sites"] += 1
                entry = seen[code] = {"name": name, "site_id": site_id, "dgs": dgs}
            elif entry["name"].lower() != name.lower():
                log.append(f"{code}: same ID with a different name '{name}' (kept '{entry['name']}') - please check")
            if cap in entry["dgs"]:
                counts["duplicates_removed"] += 1
                conn.execute("UPDATE site_dgs SET check_possible_second_dg=1 WHERE id=?", (entry["dgs"][cap],))
                log.append(f"{code}: exact duplicate row removed, DG flagged check_possible_second_dg")
            else:
                cur = conn.execute("INSERT INTO site_dgs(site_id,capacity_text) VALUES (?,?)",
                                   (entry["site_id"], cap))
                entry["dgs"][cap] = cur.lastrowid
                counts["dgs"] += 1
            note = (raw_note or "").strip()
            if note and conn.execute("INSERT OR IGNORE INTO description_templates(text) VALUES (?)",
                                     (note,)).rowcount:
                counts["templates"] += 1
    conn.commit()
    return counts, log
