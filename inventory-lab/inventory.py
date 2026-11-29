"""Inventory owns reservation decisions and stock changes."""

import argparse
import os
import signal
import sqlite3
import time
from contextlib import closing

from common import DATA, Handler, LocalServer, Span

DEMO_RELEASE_NOTE = "Workshop v1"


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
                INSERT OR IGNORE INTO stock VALUES ('CAP', 10), ('CONTRACT', 10);
            """)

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


def serve(port, release, host="127.0.0.1"):
    store = Inventory(DATA / "inventory.sqlite")

    class InventoryHandler(Handler):
        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {
                    "service": "inventory",
                    "release": release,
                    "release_note": DEMO_RELEASE_NOTE,
                    "pid": os.getpid(),
                })
            if self.path.startswith("/stock/"):
                sku = self.path.removeprefix("/stock/")
                available = store.remaining(sku)
                if available is not None:
                    return self.reply(200, {"sku": sku, "available": available})
            self.reply(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/reservations":
                return self.reply(404, {"error": "not_found"})
            payload = self.reservation_payload()
            if payload is None:
                return
            span = Span.start(self.headers.get("traceparent", ""))
            key = payload["order_id"]
            span.log("inventory", "reservation_received", key)
            status, body, event = store.reserve(payload)
            span.log("inventory", event, key)
            if event == "reservation_committed" and body["decision"] == "reserved" and self.headers.get("X-Lab-Delay") == "1":
                span.log("inventory", "response_delayed_after_commit", key)
                time.sleep(1.5)
            self.reply(status, body)

    with LocalServer((host, port), InventoryHandler) as server:
        print(f"Inventory {release} is listening on {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--version", default=os.environ.get("LAB_RELEASE", "v1"))
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    serve(args.port, args.version, args.host)
