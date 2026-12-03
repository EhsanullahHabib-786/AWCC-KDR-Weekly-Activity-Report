"""Site search engine: find sites by name or ID and return their full history for a date range."""
from app.services.activities import fetch_rows


def find_sites(conn, query):
    like = f"%{query.strip()}%"
    return [dict(r) for r in conn.execute(
        "SELECT id, site_code, name, province, region FROM sites "
        "WHERE site_code LIKE ? OR name LIKE ? ORDER BY site_code", (like, like))]


def site_history(conn, query, start, end):
    """Every activity (all provinces, every type) for sites matching the query, oldest first."""
    ids = [s["id"] for s in find_sites(conn, query)]
    return fetch_rows(conn, start, end, site_ids=ids)
