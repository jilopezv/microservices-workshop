"""SQLite inventory and reservation decisions."""

import sqlite3
from contextlib import closing

DEMO_STOCK = (("CAP", 10), ("CONTRACT", 10))


def reset_inventory(db, *, schema="main"):
    """Restore the workshop stock inside the caller's SQLite transaction."""
    db.execute(f"DELETE FROM {schema}.reservations")
    db.execute(f"DELETE FROM {schema}.stock")
    db.executemany(f"INSERT INTO {schema}.stock VALUES (?, ?)", DEMO_STOCK)


class Inventory:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS stock (sku TEXT PRIMARY KEY, available INTEGER);
                CREATE TABLE IF NOT EXISTS reservations (
                    order_id TEXT PRIMARY KEY, sku TEXT, quantity INTEGER, decision TEXT
                );
            """)
            db.executemany("INSERT OR IGNORE INTO stock VALUES (?, ?)", DEMO_STOCK)

    def reset(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            reset_inventory(db)

    def remaining(self, sku):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT available FROM stock WHERE sku = ?", (sku,)).fetchone()
            return row[0] if row else None

    def reserve(self, payload):
        order_id, sku, quantity = (payload[k] for k in ("order_id", "sku", "quantity"))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            saved = db.execute(
                "SELECT sku, quantity, decision FROM reservations WHERE order_id = ?", (order_id,)
            ).fetchone()
            if saved:
                if saved[:2] != (sku, quantity):
                    return 409, {"error": "order_id_conflict"}, "key_conflict"
                return 200, {**payload, "decision": saved[2]}, "reservation_replayed"
            changed = db.execute(
                "UPDATE stock SET available = available - ? WHERE sku = ? AND available >= ?",
                (quantity, sku, quantity),
            ).rowcount
            decision = "reserved" if changed else "declined"
            db.execute("INSERT INTO reservations VALUES (?, ?, ?, ?)", (order_id, sku, quantity, decision))
            return 200, {**payload, "decision": decision}, "reservation_committed"
