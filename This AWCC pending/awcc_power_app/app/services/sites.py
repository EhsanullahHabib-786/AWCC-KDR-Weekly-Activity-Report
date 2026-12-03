"""Adding sites (and their DGs) from the app."""


def _cap(text: str) -> str:
    text = text.strip()
    try:
        return f"{float(text.lower().replace('kva', '').strip()):g} kVA"
    except ValueError:
        return text


def add_site(conn, code, name, province, region, capacities):
    code, name = code.strip().upper(), name.strip()
    if not code or not name:
        raise ValueError("Site ID and site name are both required.")
    if conn.execute("SELECT 1 FROM sites WHERE site_code=?", (code,)).fetchone():
        raise ValueError(f"A site with ID {code} already exists.")
    caps = [_cap(c) for c in capacities if c.strip()] or [""]
    with conn:
        site_id = conn.execute("INSERT INTO sites(site_code,name,province,region) VALUES (?,?,?,?)",
                               (code, name, province, region)).lastrowid
        conn.executemany("INSERT INTO site_dgs(site_id,capacity_text) VALUES (?,?)", [(site_id, c) for c in caps])
    return site_id
