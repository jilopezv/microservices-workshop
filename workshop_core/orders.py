"""Order checkout and SQLite status."""

import sqlite3
from contextlib import closing

from .common import InventoryUnavailable


class Orders:
    def __init__(self, path, reserve):
        self.path = path
        self.reserve = reserve
        path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY, sku TEXT, quantity INTEGER, status TEXT
                );
                CREATE TABLE IF NOT EXISTS reset_pending (id INTEGER PRIMARY KEY CHECK (id = 1));
            """)

    def reset_pending(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT 1 FROM reset_pending").fetchone() is not None

    def start_reset(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("INSERT OR IGNORE INTO reset_pending VALUES (1)").rowcount == 1

    def finish_reset(self, *, clear_orders=True):
        with closing(sqlite3.connect(self.path)) as db, db:
            if clear_orders:
                db.execute("DELETE FROM orders")
            db.execute("DELETE FROM reset_pending")

    def checkout(self, payload, span, slow=False):
        key, sku, quantity = (payload[k] for k in ("order_id", "sku", "quantity"))
        span.log("orders", "checkout_started", key)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO orders VALUES (?, ?, ?, 'pending')", (key, sku, quantity))
            saved_sku, saved_quantity, status = db.execute(
                "SELECT sku, quantity, status FROM orders WHERE order_id = ?", (key,)
            ).fetchone()
        if (sku, quantity) != (saved_sku, saved_quantity):
            return 409, {"error": "order_id_conflict", "trace_id": span.trace_id}
        result = {**payload, "status": status, "trace_id": span.trace_id}
        if status != "pending":
            span.log("orders", "checkout_replayed", key)
            return 200, result
        try:
            upstream_status, reservation = self.reserve(payload, span, slow)
        except NotImplementedError:
            return 501, {**result, "error": "complete starter_client.py or use --checkpoint"}
        except InventoryUnavailable as unavailable:
            span.log("orders", "inventory_timeout" if unavailable.status == 504 else "inventory_unavailable", key)
            return unavailable.status, {**result, "error": "reservation_outcome_unknown"}
        if upstream_status != 200:
            return upstream_status, {**result, **reservation}

        status = "confirmed" if reservation["decision"] == "reserved" else "declined"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE orders SET status = ? WHERE order_id = ? AND status = 'pending'", (status, key))
        span.log("orders", f"checkout_{status}", key)
        return 200, {**result, "status": status}
