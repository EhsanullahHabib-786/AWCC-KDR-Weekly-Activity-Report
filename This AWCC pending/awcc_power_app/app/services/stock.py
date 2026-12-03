"""Used-parts store: dismantled/repaired stock with non-negative checks and reversal.
These helpers never commit; the caller wraps them in one transaction."""


class InsufficientStock(Exception):
    pass


def get_qty(conn, item_id, condition) -> float:
    row = conn.execute("SELECT qty FROM used_parts_store WHERE item_id=? AND item_condition=?",
                       (item_id, condition)).fetchone()
    return row["qty"] if row else 0.0


def _apply(conn, item_id, condition, delta, activity_id=None, note=""):
    if get_qty(conn, item_id, condition) + delta < -1e-9:
        name = conn.execute("SELECT name FROM item_catalog WHERE id=?", (item_id,)).fetchone()["name"]
        raise InsufficientStock(f"Not enough '{name}' ({condition}) in the used-parts store "
                                f"(available {get_qty(conn, item_id, condition):g}).")
    conn.execute("INSERT INTO used_parts_store(item_id,item_condition,qty) VALUES (?,?,?) "
                 "ON CONFLICT(item_id,item_condition) DO UPDATE SET qty=qty+excluded.qty",
                 (item_id, condition, delta if delta > 0 else 0))
    if delta < 0:
        conn.execute("UPDATE used_parts_store SET qty=qty+? WHERE item_id=? AND item_condition=?",
                     (delta, item_id, condition))
    conn.execute("INSERT INTO store_movements(item_id,item_condition,delta,activity_id,note) VALUES (?,?,?,?,?)",
                 (item_id, condition, delta, activity_id, note))


def add(conn, item_id, condition, qty, activity_id=None, note=""):
    _apply(conn, item_id, condition, abs(qty), activity_id, note)


def remove(conn, item_id, condition, qty, activity_id=None, note=""):
    _apply(conn, item_id, condition, -abs(qty), activity_id, note)


def reverse_activity(conn, activity_id):
    """Undo every store movement made by an activity (used when the activity is deleted)."""
    moves = conn.execute("SELECT id,item_id,item_condition,delta FROM store_movements WHERE activity_id=?",
                         (activity_id,)).fetchall()
    for m in moves:
        _apply(conn, m["item_id"], m["item_condition"], -m["delta"], None, f"reversal of activity {activity_id}")
    conn.execute("DELETE FROM store_movements WHERE activity_id=?", (activity_id,))
    # drop the reversal rows too (they carry activity_id NULL and a reversal note)
    conn.execute("DELETE FROM store_movements WHERE note=?", (f"reversal of activity {activity_id}",))
